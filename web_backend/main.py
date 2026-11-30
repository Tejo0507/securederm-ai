"""
SecureDerm AI — Web Platform Backend.

Run with:
    python -m web_backend.main

Environment variables (all optional, safe defaults for local dev):
    ENV             "development" (default) or "production". Production
                    disables uvicorn's autoreload and hides error internals.
    HOST            interface to bind. Defaults to 127.0.0.1 (loopback
                    only) — set to 0.0.0.0 explicitly to accept
                    connections from other machines on the network.
    PORT            defaults to 8001.
    CORS_ORIGINS    comma-separated list of allowed frontend origins.
"""

import logging
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config.body_limit import StreamingBodyLimit
from web_backend.database import engine, Base, SessionLocal, run_migrations
from web_backend.db_models import MLModel
from web_backend.request_id import (
    HEADER_NAME as REQUEST_ID_HEADER,
    RequestIdFilter,
    current_request_id,
    resolve_request_id,
    set_request_id,
)
from web_backend.routers import (
    auth_router,
    history_router,
    hospital_router,
    predict_router,
    training_router,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(request_id)s] %(name)s: %(message)s",
)
# basicConfig's format needs every record to carry request_id, so the filter
# goes on the handlers (a logger-level filter would skip child loggers).
for _handler in logging.getLogger().handlers:
    _handler.addFilter(RequestIdFilter())
logger = logging.getLogger("web_backend")

IS_PRODUCTION = os.getenv("ENV", "development").lower() == "production"
MAX_REQUEST_BODY_BYTES = 25 * 1024 * 1024  # 25 MB — generous over the 10 MB per-file upload cap

Base.metadata.create_all(bind=engine)
run_migrations()


def _seed_models() -> None:
    """Populate the marketplace with sample models on first run."""
    db = SessionLocal()
    try:
        _add_sample_models(db)
    except Exception:
        db.rollback()
        raise
    finally:
        # Closed even when the insert fails, so a failed start does not
        # leave a connection (and SQLite's write lock) held.
        db.close()


def _add_sample_models(db) -> None:
    if db.query(MLModel).count() == 0:
        samples = [
            MLModel(
                model_name="Wound Type Classifier v1",
                version=1,
                accuracy=0.72,
                description=(
                    "Classifies 10 wound types including burns, surgical wounds, and "
                    "pressure ulcers. Trained across 2 hospital nodes with differential "
                    "privacy."
                ),
                hospital_count=2,
            ),
            MLModel(
                model_name="Surgical Infection Detector v2",
                version=2,
                accuracy=0.81,
                description=(
                    "Detects early signs of surgical wound infection. Federated model "
                    "trained by 5 hospitals with 4,200 annotated images."
                ),
                hospital_count=5,
            ),
            MLModel(
                model_name="Diabetic Ulcer Severity Model",
                version=1,
                accuracy=0.76,
                description=(
                    "Grades diabetic foot ulcer severity from stage 1-4. Privacy-preserving "
                    "training ensures patient data never leaves hospital networks."
                ),
                hospital_count=3,
            ),
            MLModel(
                model_name="Burn Depth Estimator",
                version=3,
                accuracy=0.69,
                description=(
                    "Estimates burn depth (superficial, partial, full thickness) from "
                    "wound photographs. Edge-deployable for field triage."
                ),
                hospital_count=4,
            ),
            MLModel(
                model_name="Pressure Wound Risk Predictor",
                version=1,
                accuracy=0.84,
                description=(
                    "Predicts pressure wound formation risk based on wound area imaging. "
                    "Top-performing federated model in the SecureDerm network."
                ),
                hospital_count=8,
            ),
        ]
        db.add_all(samples)
        db.commit()


@asynccontextmanager
async def lifespan(application: FastAPI):
    _seed_models()
    yield


app = FastAPI(
    title="SecureDerm AI Platform",
    version="1.0.0",
    lifespan=lifespan,
    # Don't expose interactive API docs / schema on a production deployment
    # — they're a convenient map of every endpoint for an attacker.
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

_default_cors_origins = "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000"
_cors_origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", _default_cors_origins).split(",") if o.strip()
]
if "*" in _cors_origins:
    # A wildcard with allow_credentials=True would let any website make
    # authenticated requests with a visitor's session cookie.
    logger.warning("Ignoring '*' in CORS_ORIGINS: credentialed requests need explicit origins.")
    _cors_origins = [o for o in _cors_origins if o != "*"]


# Added first, so it is the innermost layer: it counts the bytes of requests
# that declare no length, which the header check below cannot see.
app.add_middleware(StreamingBodyLimit, max_bytes=lambda: MAX_REQUEST_BODY_BYTES)


API_CSP = "default-src 'none'; frame-ancestors 'none'"
# FastAPI's Swagger UI and ReDoc pages load their scripts and styles from a CDN
# and start them with an inline script, all of which API_CSP blocks.
DOCS_CSP = (
    "default-src 'none'; frame-ancestors 'none'; connect-src 'self'; "
    "script-src https://cdn.jsdelivr.net 'unsafe-inline'; "
    "style-src https://cdn.jsdelivr.net https://fonts.googleapis.com 'unsafe-inline'; "
    "font-src https://fonts.gstatic.com; worker-src blob:; "
    "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.redoc.ly"
)


def _content_security_policy(path: str) -> str:
    """The strict policy everywhere except the interactive docs pages, which
    only exist outside production (their URLs are None there)."""
    docs_pages = (app.docs_url, app.redoc_url)
    return DOCS_CSP if path in docs_pages else API_CSP


@app.middleware("http")
async def _security_headers_and_body_limit(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_REQUEST_BODY_BYTES:
        response = JSONResponse(status_code=413, content={"detail": "Request body too large."})
    else:
        try:
            response = await call_next(request)
        except Exception as exc:
            # Answered here rather than left to the outermost error handler,
            # which runs outside the CORS layer: the browser then hid the reply
            # and the dashboard reported the server as unreachable.
            response = await unhandled_exception_handler(request, exc)

    # Applied to the early 413 and to a 500 as well as to routed responses.
    # Defense-in-depth headers appropriate for a same-origin API server.
    # CSP is deliberately restrictive: apart from the development docs pages
    # this backend only serves JSON (and cookies), so there's no reason to
    # allow any script/style source at all.
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = _content_security_policy(request.url.path)
    if IS_PRODUCTION:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


@app.middleware("http")
async def _request_id(request: Request, call_next):
    # Added after the middleware above, so it is the outer layer: even a
    # request that body-limit rejects gets an ID in the response and the logs.
    request_id = resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
    # Not reset afterwards: every request runs in its own task context, and
    # the 500 handler (which runs after this frame unwinds) still needs it.
    set_request_id(request_id)
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response


# Added last, so it is the outermost layer. Starlette wraps in reverse order of
# registration, and a response produced by an inner middleware (the body-size
# 413, in particular) never passes back through a CORS layer sitting inside it:
# the browser then hides the real error behind a generic network failure.
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Browsers hide every response header outside the safelist from cross-origin
    # JavaScript unless it is listed here; the dashboard needs these to pace
    # itself and to show "try again in N seconds".
    expose_headers=[
        REQUEST_ID_HEADER, "X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After",
    ],
)


app.include_router(auth_router.router, prefix="/api/auth", tags=["auth"])
app.include_router(hospital_router.router, prefix="/api", tags=["hospital"])
app.include_router(training_router.router, prefix="/api", tags=["training"])
app.include_router(predict_router.router, prefix="/api", tags=["predict"])
app.include_router(history_router.router, prefix="/api", tags=["history"])


@app.exception_handler(RequestValidationError)
async def readable_validation_error(request: Request, exc: RequestValidationError):
    """FastAPI's default 422 body is {"detail": [{"loc", "msg", "type"}, ...]}.
    The frontend (and any other API consumer) expects `detail` to be a
    plain string to show to the user; left as-is, a validation failure on
    signup/login renders as the literal text "[object Object]" instead of
    e.g. "Password too common". Flatten it to the first, most relevant
    message instead."""
    return JSONResponse(
        status_code=422,
        content={"detail": validation_message(exc.errors()[0])},
    )


_CUSTOM_PREFIX = "Value error, "


def validation_message(error: dict) -> str:
    """One validation error as a sentence a person can act on.

    - Messages our own validators raise are already written for people;
      pydantic only prefixes them with "Value error, ".
    - The email library's explanations ("The part after the @-sign is a
      special-use or reserved name...") are accurate but not helpful.
    - Other form fields get a readable label; query parameters keep their
      exact name, since that is what a caller has to fix.
    """
    loc: tuple = error.get("loc") or ()
    field = str(loc[-1]) if loc else "input"
    message = str(error.get("msg", "Invalid value"))
    in_body = bool(loc) and loc[0] == "body"

    if message.startswith(_CUSTOM_PREFIX):
        return message[len(_CUSTOM_PREFIX):]
    if in_body and "email" in field and "email address" in message:
        return "Enter a valid email address."
    if in_body:
        label = field.replace("_", " ").capitalize()
        return f"{label}: {message[:1].lower()}{message[1:]}"
    return f"{field}: {message}"


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Never let a raw traceback / exception message reach the client —
    it can leak file paths, query text, or other internals. Log the real
    thing server-side and return a generic message instead."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    # As a last resort this handler runs outside the middleware stack, so tag
    # the response here.
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
        headers={REQUEST_ID_HEADER: current_request_id()},
    )


@app.get("/api/health")
async def health():
    # Actually touch the database: a health check that always says "ok" keeps
    # a container looking healthy while every real request fails.
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
    except Exception:
        logger.exception("Health check: database unreachable")
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return {"status": "ok", "service": "SecureDerm AI Platform"}


@app.get("/api/health/ready")
async def readiness():
    """Whether this instance can do useful work, for load balancers and
    orchestrators: 503 if the database is unreachable; 200 "degraded" when it
    is up but no trained model is deployed (everything except diagnosis works)."""
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
    except Exception:
        logger.exception("Readiness: database unreachable")
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "checks": {"database": "down"}},
        )

    # The first call imports torch and hashes the checkpoint; do that in a worker
    # thread so a slow probe never stalls the event loop for everyone else.
    def _model_available() -> bool:
        from model.inference import model_info

        return bool(model_info()["available"])

    model_ready = await run_in_threadpool(_model_available)
    return {
        "status": "ready" if model_ready else "degraded",
        "checks": {"database": "ok", "model": "ok" if model_ready else "missing"},
    }


if __name__ == "__main__":
    uvicorn.run(
        "web_backend.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8001")),
        reload=not IS_PRODUCTION,
    )
