import hashlib
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Path as PathParam,   # `Path` is pathlib's in this module
    Query,
    Request,
    UploadFile,
)
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func
from sqlalchemy.orm import Session

from web_backend.audit import audit
from web_backend.limits import MAX_DB_INT, MAX_OFFSET
from web_backend.database import get_db
from web_backend.db_models import Hospital, Dataset, FederatedRound, MLModel
from web_backend.auth import get_current_hospital, verify_csrf
from web_backend.image_validation import MAX_FILE_SIZE_BYTES, is_genuine_image, sanitize_image

# Overridable so tests can point uploads at a throwaway directory instead
# of writing real files into the project's own datasets/uploads/ on every
# run — the same isolation problem DATABASE_URL had before it was fixed.
_DEFAULT_UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "datasets" / "uploads"
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(_DEFAULT_UPLOAD_DIR)))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILES_PER_REQUEST = 100
MAX_IMAGES_PER_HOSPITAL = 20_000
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100

router = APIRouter()


def default_dataset_name(hospital_name: str) -> str:
    """The title a hospital's dataset gets when its first images arrive."""
    return f"{hospital_name} Dataset"[:200]


def _clean_upload(content: bytes) -> tuple[str, bytes] | None:
    """(stored file name, metadata-free bytes) for an acceptable image, else None.

    Decoding and re-encoding is CPU-bound: call it from a worker thread.
    """
    if not content or not is_genuine_image(content):
        return None  # reject empty / spoofed-content-type / non-image files
    # Strip EXIF/GPS/etc. and store under a name derived from the pixel data:
    # the client's filename often contains a patient name or ID and must not
    # be persisted. Identical images collapse to one file.
    try:
        clean, ext = sanitize_image(content)
    except Exception:
        return None
    return f"{hashlib.sha256(clean).hexdigest()[:32]}{ext}", clean


def _store(dest: Path, content: bytes) -> None:
    """Write a new image, leaving nothing behind if the write fails.

    A truncated file (a full disk, say) would keep the name derived from the
    whole image, so uploading it again was counted as a duplicate and the
    damaged copy stayed.
    """
    try:
        with open(dest, "wb") as out:
            out.write(content)
    except OSError:
        dest.unlink(missing_ok=True)
        raise


@router.post("/datasets/upload")
async def upload_dataset(
    request: Request,
    files: list[UploadFile] = File(...),
    hospital: Hospital = Depends(get_current_hospital),
    db: Session = Depends(get_db),
):
    verify_csrf(request)
    if len(files) > MAX_FILES_PER_REQUEST:
        raise HTTPException(
            status_code=413,
            detail=f"Too many files in one request (max {MAX_FILES_PER_REQUEST}).",
        )

    hospital_dir = UPLOAD_DIR / str(hospital.id)
    hospital_dir.mkdir(parents=True, exist_ok=True)

    existing_count = sum(1 for p in hospital_dir.iterdir() if p.is_file())

    saved = 0
    duplicates = 0
    quota_hit = False
    for f in files:
        if not f.filename:
            continue

        content = await f.read(MAX_FILE_SIZE_BYTES + 1)
        if len(content) > MAX_FILE_SIZE_BYTES:
            continue  # reject oversized file, keep processing the rest
        # Up to 100 images of 10 MB each: processing them on the event loop
        # stalled every other request for the whole upload.
        prepared = await run_in_threadpool(_clean_upload, content)
        if prepared is None:
            continue
        name, clean = prepared
        dest = hospital_dir / name
        if dest.exists():
            # Same pixels as an image already stored: nothing to write, and
            # leaving the file alone keeps its original upload time.
            duplicates += 1
        else:
            # Per-hospital cap so one account can't fill the server's disk.
            if existing_count >= MAX_IMAGES_PER_HOSPITAL:
                quota_hit = True
                break
            existing_count += 1
            _store(dest, clean)
        saved += 1

    # Recomputed from what's actually on disk rather than incremented by
    # `saved` — a file whose name collides with one already uploaded
    # (a re-upload, or just a repeated filename across two batches)
    # overwrites the existing file, so incrementing by `saved` would
    # count it twice: image_count would climb past the real number of
    # files in the directory. This also self-heals if the two ever
    # drifted apart for any other reason.
    actual_count = sum(1 for p in hospital_dir.iterdir() if p.is_file())

    ds = db.query(Dataset).filter(Dataset.hospital_id == hospital.id).first()
    if ds:
        ds.image_count = actual_count
    elif actual_count:
        # Only once there is something to describe: a request in which every
        # file was rejected used to list an empty dataset.
        db.add(Dataset(
            hospital_id=hospital.id,
            name=default_dataset_name(hospital.name),
            dataset_path=str(hospital_dir),
            image_count=actual_count,
        ))
    db.commit()

    # Raised only after the commit so the stored count reflects what was
    # saved before the cap was reached.
    if quota_hit and saved == 0:
        raise HTTPException(
            status_code=413,
            detail=f"Dataset limit reached ({MAX_IMAGES_PER_HOSPITAL} images).",
        )

    audit("dataset_upload", hospital.id, images=saved)
    # `uploaded` is every file accepted; `duplicates` is how many of those were
    # already stored, so `uploaded - duplicates` is what actually grew the dataset.
    return {
        "uploaded": saved,
        "duplicates": duplicates,
        "total_images": actual_count,
        "quota_reached": quota_hit,
    }


def wipe_hospital_files(hospital_id: int) -> int:
    """Delete every stored image for a hospital; returns how many were removed."""
    hospital_dir = UPLOAD_DIR / str(hospital_id)
    if not hospital_dir.is_dir():
        return 0
    removed = sum(1 for p in hospital_dir.iterdir() if p.is_file())
    shutil.rmtree(hospital_dir, ignore_errors=True)
    return removed


@router.delete("/datasets")
async def delete_datasets(
    request: Request,
    hospital: Hospital = Depends(get_current_hospital),
    db: Session = Depends(get_db),
):
    """Erase all of this hospital's uploaded images and their dataset records."""
    verify_csrf(request)
    removed = wipe_hospital_files(hospital.id)
    db.query(Dataset).filter(Dataset.hospital_id == hospital.id).delete()
    db.commit()
    audit("dataset_erased", hospital.id, images=removed)
    return {"deleted_images": removed}


@router.get("/datasets/summary")
async def dataset_summary(hospital: Hospital = Depends(get_current_hospital)):
    """What this hospital has stored on the server: image count, disk usage,
    breakdown by file format, and how close it is to the upload quota.
    Read from disk, so it reflects the files themselves."""
    hospital_dir = UPLOAD_DIR / str(hospital.id)
    count = total_bytes = 0
    formats: dict[str, int] = {}
    oldest = newest = None
    if hospital_dir.is_dir():
        for path in hospital_dir.iterdir():
            if not path.is_file():
                continue
            info = path.stat()
            count += 1
            total_bytes += info.st_size
            ext = path.suffix.lstrip(".").lower() or "unknown"
            formats[ext] = formats.get(ext, 0) + 1
            oldest = info.st_mtime if oldest is None else min(oldest, info.st_mtime)
            newest = info.st_mtime if newest is None else max(newest, info.st_mtime)

    def _iso(ts):
        if not ts:
            return None
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="seconds")

    return {
        "images": count,
        "total_bytes": total_bytes,
        "formats": dict(sorted(formats.items(), key=lambda kv: (-kv[1], kv[0]))),
        "quota": MAX_IMAGES_PER_HOSPITAL,
        "quota_used": round(count / MAX_IMAGES_PER_HOSPITAL, 4),
        "oldest_upload": _iso(oldest),
        "newest_upload": _iso(newest),
    }


@router.get("/datasets/images")
async def list_dataset_images(
    hospital: Hospital = Depends(get_current_hospital),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
):
    """The images stored for this hospital, newest first: name, size and
    upload time only (the pixels are never served back)."""
    hospital_dir = UPLOAD_DIR / str(hospital.id)
    files = []
    if hospital_dir.is_dir():
        for path in hospital_dir.iterdir():
            if path.is_file():
                info = path.stat()
                files.append((info.st_mtime, path.name, info.st_size))
    files.sort(reverse=True)
    return {
        "total": len(files),
        "items": [
            {
                "name": name,
                "size_bytes": size,
                "uploaded_at": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(
                    timespec="seconds"
                ),
            }
            for mtime, name, size in files[offset:offset + limit]
        ],
    }


_STORED_IMAGE_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|png|bmp|tif|webp)$")


@router.delete("/datasets/images/{name}")
async def delete_dataset_image(
    name: str,
    request: Request,
    hospital: Hospital = Depends(get_current_hospital),
    db: Session = Depends(get_db),
):
    """Erase one stored image by the name `GET /datasets/images` reported."""
    verify_csrf(request)
    # Names are generated server-side (hash + extension), so anything else is
    # either a typo or a path-traversal attempt and never reaches the filesystem.
    if not _STORED_IMAGE_NAME.fullmatch(name):
        raise HTTPException(status_code=422, detail="name: not a stored image name")
    path = UPLOAD_DIR / str(hospital.id) / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")
    path.unlink()

    remaining = sum(1 for p in path.parent.iterdir() if p.is_file())
    dataset = db.query(Dataset).filter(Dataset.hospital_id == hospital.id).first()
    if dataset and remaining == 0:
        # Erasing the last image leaves nothing to describe. Drop the record
        # the way "delete all images" does, instead of listing an empty dataset.
        db.delete(dataset)
        db.commit()
    elif dataset:
        dataset.image_count = remaining
        db.commit()
    audit("dataset_image_erased", hospital.id, images=1)
    return {"deleted": name, "total_images": remaining}


@router.get("/datasets")
async def list_datasets(
    hospital: Hospital = Depends(get_current_hospital),
    db: Session = Depends(get_db),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
):
    datasets = (
        db.query(Dataset)
        .filter(Dataset.hospital_id == hospital.id)
        .order_by(Dataset.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": d.id,
            "name": d.name,
            "image_count": d.image_count,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in datasets
    ]


def _serialize_model(m: MLModel) -> dict:
    return {
        "id": m.id,
        "model_name": m.model_name,
        "version": m.version,
        "accuracy": m.accuracy,
        "description": m.description,
        "hospital_count": m.hospital_count,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@router.get("/models")
async def list_models(
    db: Session = Depends(get_db),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
):
    models = (
        db.query(MLModel)
        # Models saved together share a timestamp; the id keeps their order,
        # and so the page boundaries, the same from one request to the next.
        .order_by(MLModel.created_at.desc(), MLModel.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_serialize_model(m) for m in models]


@router.get("/models/{model_id}")
async def get_model(
    model_id: Annotated[int, PathParam(ge=1, le=MAX_DB_INT)], db: Session = Depends(get_db)
):
    """One marketplace model. Public, like the marketplace listing itself."""
    model = db.get(MLModel, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found.")
    return _serialize_model(model)


@router.get("/network/stats")
async def network_stats(
    _hospital: Hospital = Depends(get_current_hospital),
    db: Session = Depends(get_db),
):
    """Network-wide totals for the dashboard. Aggregates only: nothing here
    identifies a hospital or discloses its individual dataset size."""
    latest_round = db.query(FederatedRound).order_by(FederatedRound.id.desc()).first()
    best_loss = db.query(func.min(FederatedRound.avg_loss)).scalar()
    return {
        # The same members the directory lists, so the two numbers agree.
        "hospitals": db.query(func.count(Hospital.id))
        .filter(Hospital.email_verified.is_(True))
        .scalar(),
        "models": db.query(func.count(MLModel.id)).scalar(),
        "images": db.query(func.coalesce(func.sum(Dataset.image_count), 0)).scalar(),
        "rounds_recorded": db.query(func.count(FederatedRound.id)).scalar(),
        "latest_round": latest_round.round_number if latest_round else None,
        "latest_avg_loss": latest_round.avg_loss if latest_round else None,
        "best_avg_loss": best_loss,
    }


@router.get("/hospitals")
async def list_hospitals(
    _hospital: Hospital = Depends(get_current_hospital),
    db: Session = Depends(get_db),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
    q: str | None = Query(
        default=None, max_length=100, description="Case-insensitive match on name or location"
    ),
):
    # Only hospitals that proved they own their inbox. Pending signups are not
    # part of the network yet, and listing them handed anyone with an account
    # the names and locations of registrations nobody had confirmed.
    query = db.query(Hospital).filter(Hospital.email_verified.is_(True))
    if q and q.strip():
        # Escape LIKE wildcards so a search for "100%" or "a_b" matches literally.
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        query = query.filter(
            Hospital.name.ilike(pattern, escape="\\")
            | Hospital.location.ilike(pattern, escape="\\")
        )
    hospitals = query.order_by(Hospital.id).offset(offset).limit(limit).all()
    return [
        {"id": h.id, "name": h.name, "location": h.location}
        for h in hospitals
    ]
