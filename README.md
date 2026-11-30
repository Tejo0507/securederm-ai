<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0F2027,50:203A43,100:2C5364&height=220&section=header&text=SecureDerm%20AI&fontSize=60&fontColor=00F5D4&animation=fadeIn&fontAlignY=38&desc=Federated%20Learning%20for%20Private%20Wound%20Diagnosis&descAlignY=58&descAlign=50" width="100%" />

<img src="https://readme-typing-svg.demolab.com/?lines=Hospitals+train+locally.+Data+never+leaves+the+building.;Noised+weight+updates+in.+A+smarter+global+model+out.;Differential+privacy+by+default.+Zero+raw+images+shared.&font=Fira+Code&center=true&width=700&height=45&color=00F5D4&vCenter=true&size=20&pause=1200&background=00000000" />

<br/>

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](#)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](#)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?style=for-the-badge&logo=fastapi&logoColor=white)](#)
[![Next.js](https://img.shields.io/badge/Next.js-15-000000?style=for-the-badge&logo=next.js&logoColor=white)](#)
[![Opacus](https://img.shields.io/badge/Opacus-Differential%20Privacy-6C3EF4?style=for-the-badge&logo=meta&logoColor=white)](#)

[![CI](https://img.shields.io/github/actions/workflow/status/Tejo0507/securederm-ai/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/Tejo0507/securederm-ai/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue?style=for-the-badge)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-647%20passing-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](#testing)
[![Security Audit](https://img.shields.io/badge/security-audited-critical?style=for-the-badge&logo=shieldsdotio&logoColor=white)](#security)
[![CVEs](https://img.shields.io/badge/known%20CVEs-0-success?style=for-the-badge&logo=snyk&logoColor=white)](#security)

</div>

<br/>

## What this is

SecureDerm AI is a federated learning platform that lets multiple hospitals collaboratively train a wound classification model without ever moving patient images off-site. Each hospital trains locally on its own dataset, applies differential privacy noise to the gradients, and only the noised model weights travel to a central aggregator. Raw pixels never leave the hospital network.

The model itself is a ResNet18 backbone fine-tuned to classify ten wound types (abrasions, burns, diabetic wounds, pressure wounds, surgical wounds, and more), with a built-in "unknown, refer to a doctor" fallback for anything it does not recognize confidently.

> **Research software, not a medical device.** SecureDerm AI is a research and engineering project. It has not been clinically validated or cleared by any regulator, and its output must never replace the judgement of a qualified clinician.

<div align="center">

<img src="docs/assets/demo.gif" alt="SecureDerm AI dashboard: overview, wound prediction with a model fingerprint, private prediction history, and account settings" width="860" />

<sub>The dashboard end to end. The demo uploads a synthetic image, so the model correctly says "unrecognized pattern, refer to a doctor" instead of guessing.</sub>

</div>

<br/>

<div align="center">
<img src="https://raw.githubusercontent.com/catppuccin/catppuccin/main/assets/footers/gray0_ctp_on_line.svg" width="100%"/>
</div>

## How it flows

```mermaid
flowchart LR
    subgraph HA["Hospital A"]
        A1[Private Wound Images] --> A2[Local Training]
        A2 --> A3[Opacus Differential Privacy]
    end

    subgraph HB["Hospital B"]
        B1[Private Wound Images] --> B2[Local Training]
        B2 --> B3[Opacus Differential Privacy]
    end

    subgraph HC["Hospital C"]
        C1[Private Wound Images] --> C2[Local Training]
        C2 --> C3[Opacus Differential Privacy]
    end

    A3 -- noised weight updates --> AGG
    B3 -- noised weight updates --> AGG
    C3 -- noised weight updates --> AGG

    AGG[["Aggregation Server\nFedAvg"]] --> GM[(Global Model)]
    GM -- next round weights --> A2
    GM -- next round weights --> B2
    GM -- next round weights --> C2
    GM --> EDGE[Edge Deployment / Inference API]

    style AGG fill:#00F5D4,stroke:#0F2027,stroke-width:2,color:#0F2027
    style GM fill:#203A43,stroke:#00F5D4,stroke-width:2,color:#fff
    style EDGE fill:#2C5364,stroke:#00F5D4,stroke-width:2,color:#fff
```

No hospital ever sees another hospital's data. Only model weights cross the wire, trained with clipped and noised gradients. The app does not encrypt them itself, so put a TLS reverse proxy in front of the aggregator when nodes connect over a network.

<br/>

## Features

| | |
|---|---|
| **Privacy by design** | Opacus-based differential privacy (configurable epsilon/delta) on every local training round |
| **ResNet18 classifier** | 10-class wound classification with an out-of-distribution "unknown" safety net |
| **FedAvg aggregation** | Weighted federated averaging across an arbitrary number of hospital nodes |
| **Hardened API layer** | Token-gated node registration, signed session tokens, rate-limited auth endpoints |
| **Modern web console** | Next.js dashboard for live training rounds, model marketplace, and hospital directory |
| **Verified email accounts** | Signup requires proving control of the email address before login works |
| **Live wound prediction** | Upload a photo, or up to ten at once, and get a classification with an honest confidence score |
| **Prediction history** | Every diagnosis is logged as a result only (never the image) with the model fingerprint that made it; browse, filter, export as CSV, or erase it |
| **Traceable models** | Each result carries the deployed checkpoint's fingerprint, also shown in the dashboard |
| **Account controls** | Edit the hospital profile, change the password, or sign out of every device at once |
| **Operational visibility** | Per-request correlation IDs in responses and logs, and a Prometheus `/metrics` endpoint on the aggregator |
| **Real test coverage** | 647 automated tests across the model, aggregator, and web backend, plus browser tests for the web app |

<br/>

## Tech stack

<div align="center">

| Layer | Technology |
|---|---|
| Model | PyTorch, TorchVision (ResNet18) |
| Privacy | Opacus (differential privacy) |
| Aggregation server | FastAPI, Uvicorn |
| Hospital node client | Python, Requests |
| Web backend | FastAPI, SQLAlchemy, SQLite |
| Web frontend | Next.js 15, React 18, Tailwind CSS, Framer Motion, Three.js, Recharts |
| Testing | Pytest, HTTPX, Playwright |

</div>

<br/>

## Quick start

### 1. Set up the Python environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Start the aggregation server

```bash
python -m aggregator.server
```

### 3. Spin up hospital nodes (separate terminals)

A node trains on the images in `datasets/<node name>/`. The repository ships no
patient data, so create synthetic datasets first:

```bash
python -m scripts.generate_mock_data

python -m hospital_node.client --node hospital_A
python -m hospital_node.client --node hospital_B
```

### 4. Configure the web backend (optional, but recommended)

```bash
cp .env.example .env
# fill in JWT_SECRET, and SMTP_* if you want real verification emails.
# See .env.example for what each variable does and its safe defaults.
```

Without a `.env`, the app still runs: sessions get a random per-process
secret (fine for local dev, resets on restart) and verification emails
are logged to the console instead of sent.

### 5. Run the web platform (backend + frontend)

```bash
# Terminal 1: API backend
python -m web_backend.main

# Terminal 2: Next.js dashboard
cd web
npm install
npm run dev
```

### 6. Run the test suite

```bash
pytest -v
```

<br/>

## Web API

All routes below live under `/api`, need a signed-in session cookie (except `GET /models/{id}`), and (for anything that changes data) the `X-CSRF-Token` header. With `ENV` unset, interactive docs are served at `/docs`.

| Endpoint | What it does |
|---|---|
| `POST /predict` | Classify one image |
| `POST /predict/batch` | Classify up to 10 images; a bad file is reported in its own slot, the rest still run |
| `GET /model/info` | Fingerprint, size and update time of the deployed model, plus its classes and unknown threshold |
| `GET /predictions` | Your prediction history, newest first. Filters: `label`, `unknown`, `model_id`, `since`, `until`, `min_confidence`, `max_confidence`; paging: `limit`, `offset` |
| `GET /predictions/{id}` | One history entry |
| `DELETE /predictions/{id}` | Erase one history entry |
| `GET /predictions/summary` | Totals, unknown rate, average confidence, counts per class and per model |
| `GET /predictions/timeline` | Diagnoses per UTC day for the last `days` days (1 to 365), empty days included |
| `GET /predictions/export` | The (filtered) history as a CSV download |
| `DELETE /predictions` | Erase the whole history |
| `GET /datasets/summary` | Stored image count, disk usage, formats and quota used |
| `GET /datasets/images` | The stored images (name, size, upload time only), newest first |
| `DELETE /datasets/images/{name}` | Erase one stored image |
| `POST /datasets/upload` | Store images. The reply gives `uploaded` (files accepted), `duplicates` (already stored, so they added nothing) and `total_images` |
| `GET /hospitals?q=` | The hospital directory (verified hospitals only), optionally searched by name or location |
| `GET /models/{id}` | One marketplace model |
| `GET /network/stats` | Network-wide totals and federated round figures (aggregates only; the hospital count is verified members) |
| `GET /federated/rounds` | The 20 most recently recorded rounds, newest first |
| `GET /training/metrics` | The latest 100 recorded rounds, oldest first |
| `POST /training/stop` | Stop your running training simulation |
| `GET /auth/activity` | Your audit trail, including `training_started`, `training_stopped` and `training_completed`. Filters: `action` (comma-separated), `since` (ISO-8601) |
| `GET /auth/export` | Download a JSON copy of your profile, dataset records, history and activity |
| `PATCH /auth/me` | Change the hospital name and/or location (a dataset still titled after the old name is renamed too) |
| `POST /auth/logout-all` | End every session on the account |

Two unauthenticated endpoints suit load balancers: `GET /api/health` (liveness) and `GET /api/health/ready`, which answers `503` if the database is down and `200 "degraded"` when only the trained model is missing.

Inference is limited to `PREDICT_RATE_LIMIT_PER_MINUTE` images per account per minute (default 30, `0` disables). Prediction responses carry `X-RateLimit-Limit` and `X-RateLimit-Remaining`; over the limit the API answers `429` with a `Retry-After` header. Every response carries an `X-Request-ID` that also appears in the server log lines for that request.

To classify a whole folder from the command line, run `python -m scripts.predict_folder FOLDER -o results.csv` (add `-r` to include subfolders).

<br/>

## Project structure

```
securederm-ai/
├── aggregator/            Federated aggregation server (FastAPI + FedAvg)
│   ├── server.py
│   └── fedavg.py
├── hospital_node/         Hospital training client
│   ├── client.py          Register, train, upload
│   ├── train.py           Local training loop
│   ├── dataset_loader.py  Wound image dataset loader
│   └── privacy_layer.py   Differential privacy (Opacus)
├── model/                 Model architecture and inference
│   ├── architecture.py    ResNet18 wound classifier
│   └── inference.py       Shared inference path with OOD detection
├── web_backend/           Hospital-facing API (auth, uploads, training sim)
│   ├── auth.py
│   ├── routers/
│   └── database.py
├── web/                   Next.js dashboard and marketing site
├── config/                Centralized configuration
│   └── settings.py
├── scripts/               Utility and demo scripts
├── tests/                 Automated test suite
└── docs/                  Project documentation
```

<br/>

## Security

<div align="center">
<img src="https://raw.githubusercontent.com/catppuccin/catppuccin/main/assets/footers/gray0_ctp_on_line.svg" width="100%"/>
</div>

This project has been through a full security and data integrity audit. What that covered:

- **Sessions**: httpOnly, Secure, SameSite cookies (not localStorage, so a frontend XSS can't just read the token out), signed with a secret generated per-process at boot if none is configured, plus double-submit CSRF protection on every state-changing request
- **Email verification**: a new hospital account can't log in until it proves control of the email address it signed up with (a real, expiring, single-use link); this also closes the door on unreachable/typo'd addresses
- **Passwords**: PBKDF2-HMAC-SHA256 with a self-describing, upgradeable iteration count (600,000 by default, OWASP's 2023 minimum), a common-password blocklist, and a login path that costs the same whether or not the email is registered (no timing-based account enumeration)
- **Federated aggregator**: node identities cannot be hijacked by re-registering an existing hospital ID, model downloads require a valid token, uploaded weight updates are validated against the global model's architecture before aggregation, and request bodies are capped to stop a malformed upload from exhausting server memory
- **Input validation**: email format and password strength are enforced at signup, and uploaded dataset/prediction images are verified to actually be images rather than trusted by their declared content type
- **Database**: SQLite foreign-key enforcement and WAL mode are turned on explicitly (SQLite defaults both off), schema changes run through a small startup migration instead of requiring a hand rebuild of the database file
- **Production posture**: interactive API docs, autoreload, and internal error details are all disabled when `ENV=production`; security headers (CSP, X-Frame-Options, etc.) are set on every response
- **Dependencies**: checked with `pip-audit` and `npm audit`; minimum versions are raised when a runtime dependency has a published fix
- **Data hygiene**: test suites run against an isolated database and never touch production data

**Not yet implemented:** Sign in with Google. The schema and endpoints are password-first; OAuth is on the roadmap but needs real Google Cloud credentials to wire up, which only the project owner can create.

<br/>

## Testing

<div align="center">

[![Pytest](https://img.shields.io/badge/647%20tests-passing-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](#)

</div>

```bash
pytest -v            # full suite
mypy                 # type check (settings in pyproject.toml)
pytest tests/test_fedavg.py -v      # federated averaging
pytest tests/test_model.py -v       # model architecture
pytest tests/test_server.py -v      # aggregation server
pytest tests/test_web_backend_auth.py -v   # auth, sessions, and email verification
pytest tests/test_predict_router.py -v     # wound prediction endpoint
pytest tests/test_prediction_history.py -v # history, batch prediction, rate limit
pytest tests/test_account_controls.py -v   # profile, sign-out-everywhere, activity filters
pytest tests/test_aggregator_metrics.py -v # Prometheus metrics
```

<br/>

## Contributing

Contributions are welcome, from bug reports and tests to new features. Start with [CONTRIBUTING.md](CONTRIBUTING.md) for setup, the checks CI runs, and the project's privacy rules. Found a vulnerability? Please report it privately via [SECURITY.md](SECURITY.md).

## License

Released under the [Apache License 2.0](LICENSE). You are free to use, modify and distribute it, including commercially, with the patent grant and notice requirements the license describes.

If SecureDerm AI is useful or interesting to you, a star helps other people working on privacy-preserving medical AI find it.

<div align="center">

[![Star History Chart](https://api.star-history.com/svg?repos=Tejo0507/securederm-ai&type=Date)](https://star-history.com/#Tejo0507/securederm-ai&Date)

</div>

<br/>

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:2C5364,50:203A43,100:0F2027&height=120&section=footer" width="100%"/>

Built for hospitals that want smarter diagnosis without giving up patient privacy.

</div>
