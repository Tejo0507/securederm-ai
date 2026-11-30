# SecureDerm AI — Running the System

## Prerequisites

- Python 3.11+ installed
- Virtual environment activated: `.\venv\Scripts\Activate.ps1`
- Dependencies installed: `pip install -r requirements.txt`

---

## Step 1 — Generate Mock Data

Before running the federated system, create test datasets:

```powershell
cd D:\securederm-ai
python -m scripts.generate_mock_data --hospitals 2 --images-per-class 25
```

This creates:
```
datasets/
  hospital_A/
    normal_healing/      (25 images)
    mild_infection/      (25 images)
    moderate_infection/  (25 images)
    severe_infection/    (25 images)
  hospital_B/
    (same structure)
```

---

## Step 2 — Start the Aggregation Server

Open **Terminal 1**:

```powershell
cd D:\securederm-ai
.\venv\Scripts\Activate.ps1
python -m aggregator.server
```

Expected output (Opacus also lists each layer it replaces; the first start
downloads the ImageNet weights):
```
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
2026-03-07 10:00:00,000 [INFO] Global model initialized (version 1)
2026-03-07 10:00:00,000 [INFO] Aggregation server ready on port 8000
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

Verify it's running: open http://127.0.0.1:8000/status in a browser.

---

## Step 3 — Run Hospital Node A

Open **Terminal 2**:

```powershell
cd D:\securederm-ai
.\venv\Scripts\Activate.ps1
python -m hospital_node.client --node hospital_A --rounds 3
```

Expected output (timings and losses vary):
```
2026-03-07 10:01:00,000 [hospital_node] Registering node 'hospital_A' ...
2026-03-07 10:01:00,000 [node.hospital_A] [hospital_A] Registered (model v1, 100 samples)
2026-03-07 10:01:00,000 [hospital_node] === Round 1/3 ===
2026-03-07 10:01:00,000 [node.hospital_A] [hospital_A] Training round 1
2026-03-07 10:01:01,000 [node.hospital_A] [hospital_A] Downloading model v1
2026-03-07 10:01:01,000 [node.hospital_A] [hospital_A] Training locally ...
2026-03-07 10:01:01,000 [hospital_node] Differential privacy enabled (Opacus)
2026-03-07 10:01:15,000 [hospital_node]   Epoch 1/1 — loss: 1.3856
2026-03-07 10:01:15,000 [hospital_node.privacy] Privacy budget: 3.00 spent over 1 rounds (remaining 97.00)
2026-03-07 10:01:15,000 [node.hospital_A] [hospital_A] Local loss: 1.3856
2026-03-07 10:01:15,000 [node.hospital_A] [hospital_A] Uploading gradients
2026-03-07 10:01:17,000 [node.hospital_A] [hospital_A] Sending update (loss=1.3856, aggregated=False, model v1)
2026-03-07 10:01:17,000 [node.hospital_A] [hospital_A] Waiting for other hospitals to finish the round
```

---

## Step 4 — Run Hospital Node B

Open **Terminal 3**:

```powershell
cd D:\securederm-ai
.\venv\Scripts\Activate.ps1
python -m hospital_node.client --node hospital_B --rounds 3
```

Expected output:
```
2026-03-07 10:01:30,000 [hospital_node] Registering node 'hospital_B' ...
2026-03-07 10:01:30,000 [node.hospital_B] [hospital_B] Registered (model v1, 100 samples)
2026-03-07 10:01:30,000 [hospital_node] === Round 1/3 ===
...
2026-03-07 10:01:45,000 [node.hospital_B] [hospital_B] Sending update (loss=1.3702, aggregated=True, model v2)
```

Once both nodes submit updates in the same round, the server aggregates automatically:
```
2026-03-07 10:01:45,000 [INFO] [Aggregator] Round 1 | Nodes: 2 | Avg Loss: 1.3779
```

---

## Step 5 — Run Tests

```powershell
cd D:\securederm-ai
.\venv\Scripts\Activate.ps1
python -m pytest tests/ -v
```

---

## Running tests in VS Code

The repo ships `.vscode/settings.json`, so after opening the folder and
selecting the `venv` interpreter, every test appears in the **Testing** panel
(beaker icon). Run or debug any test, class or file from there. Tests are
tagged so you can run just one area from a terminal or filter in the panel:

```powershell
pytest -m privacy      # DP, privacy budget, upload anonymisation
pytest -m security     # auth, integrity, abuse resistance
pytest -m federated    # aggregator, nodes, end-to-end round
pytest -m "not slow"   # skip the tests that train a real model
```

`tests/test_federated_e2e.py` runs a full two-hospital private round
(local DP training → upload → aggregation → load the new model).

## Docker Alternative

If you prefer Docker Compose:

```powershell
# Generate data first
python -m scripts.generate_mock_data

# JWT_SECRET is required (compose refuses to start without it)
$env:JWT_SECRET = python -c "import secrets; print(secrets.token_hex(32))"

# Start everything
docker compose up --build
```

This starts the aggregator, both hospital nodes, the web backend
(http://localhost:8001) and the web frontend (http://localhost:3000).
The web backend runs with `ENV=production`, which **disables the dev
shortcut that echoes the email-verification token in the signup response**
(otherwise anyone could verify an address they don't own). To create accounts
under Docker, configure `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD`, or set
`ENV=development` for a local-only demo. Published ports are bound to `127.0.0.1`; containers run as an unprivileged
user. The SQLite database lives in `./data/`, and the aggregator's global
model in `./checkpoints/`. To point the frontend at a different API URL, set
`NEXT_PUBLIC_API_URL` before `docker compose build` (it is baked into the
client bundle). If a node container restarts while its `hospital_id` is still
registered, pass that node's token via `HOSPITAL_A_TOKEN` / `HOSPITAL_B_TOKEN`.

---

## Endpoints Reference

| Endpoint              | Method | Description                    |
|-----------------------|--------|--------------------------------|
| `/node/register`      | POST   | Register a hospital node       |
| `/training/update`    | POST   | Upload model weight updates    |
| `/model/latest`       | GET    | Download latest global model with its SHA-256 (node or admin token) |
| `/model/info`         | GET    | Model version, classes and privacy mode, without the weights (node or admin token) |
| `/nodes`              | GET    | Enrolled hospitals and whether an update is waiting (admin token only) |
| `/round/metrics`      | GET    | Per-round metrics (node or admin token) |
| `/status`             | GET    | Server health check            |
| `/metrics`            | GET    | Prometheus gauges (node or admin token) |

Notes:

- `/model/latest` includes `weights_sha256`, the SHA-256 of the raw weight
  bytes. A hospital node verifies it and discards a download that does not
  match; a node still works against an older aggregator that sends no digest.
- `/nodes` needs `AGGREGATOR_ADMIN_TOKEN`: a node token is refused so one
  hospital cannot learn who else is enrolled. Tokens are never listed.
- `/metrics` exposes the model version, enrolled nodes, pending updates,
  completed rounds and the latest round's node count and average loss. It needs
  a token, sent as `X-Node-Token` or `Authorization: Bearer <token>`. A scrape
  job for Prometheus:

  ```yaml
  scrape_configs:
    - job_name: securederm-aggregator
      static_configs:
        - targets: ["127.0.0.1:8000"]
      authorization:
        credentials: "<AGGREGATOR_ADMIN_TOKEN>"
  ```

- The aggregator binds to `AGGREGATOR_HOST` (default `127.0.0.1`). Set it to
  `0.0.0.0` only when nodes connect from other machines.
- `AGGREGATOR_ADMIN_TOKEN` (optional) lets an operator read metrics and the
  model without a node token. Leave it unset to disable admin access.
- The global model is saved to `checkpoints/global_model.pt` after every
  round and restored on startup (disable with `AGGREGATOR_PERSIST=false`).
- Set `AGGREGATOR_REGISTRATION_KEY` on the aggregator, and the same variable
  on each node, so only hospitals you've given the key can enrol (new nodes
  without it get 403). `AGGREGATOR_MAX_NODES` (default 1000) caps enrolment.
- Each node keeps a privacy ledger in `logs/privacy_ledger_<node>.json` and
  stops (exit code 2) once `DP_TOTAL_EPSILON_BUDGET` (default 100, 0 = off) is
  spent across rounds.
- Prediction tuning: `INFERENCE_TEMPERATURE` (see the suggestion printed by
  `python -m scripts.evaluate_global_model`) and `INFERENCE_TTA=true`.
- The web backend limits each account to `PREDICT_RATE_LIMIT_PER_MINUTE`
  images per minute (default 30, 0 = off) because inference is CPU heavy.
- A restarted node whose `hospital_id` is still registered must set the
  `NODE_TOKEN` environment variable to its current token to re-register.
- After uploading, a node waits for the other hospitals before starting its
  next round, up to `ROUND_WAIT_TIMEOUT_SECONDS` (default 1800).
