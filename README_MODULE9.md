# Orbit Docs AI — Module 9: MLOps & LLMOps

This repository extends the Module 8 Orbit Docs AI backend. Module 9 adds a versioned AI prediction service, reproducible evaluation, MLflow experiment tracking, a release gate, request monitoring, input-drift simulation, CI and rollback demonstration.

The classifier is intentionally small and rule-based. It is a local/mock model, so it needs no paid API or secret key. This makes the evaluation reproducible on a student laptop.

## Quick start (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m pytest -q
uvicorn aiapi.main:app --reload
```

Open `http://127.0.0.1:8000/docs`. Module 8 routes remain available. Module 9 endpoints:

- `GET /mlops/health`
- `POST /mlops/predict`

Example body:

```json
{"text":"How do I request vacation days?","version":"1.1.0"}
```

Invalid short text and unsupported versions return HTTP 422.

## Reproduce MLflow experiments

```powershell
python -m mlops.evaluate
mlflow ui --backend-store-uri ./mlruns
```

Open `http://127.0.0.1:5000`. Two runs are logged: baseline `1.0.0` and candidate `1.1.0`. Each run records model version, code label, dataset SHA-256, case count, accuracy, mean confidence and a JSON evaluation artifact. `reports/run_comparison.json` is a convenient side-by-side record.

The fixed golden dataset is `data/golden_dataset.json` (24 labeled cases). Metrics:
- **Correctness / accuracy:** fraction of predictions matching the expected label.
- **Mean confidence:** average confidence assigned by the classifier.

Release thresholds are in `mlops/evaluate.py`: accuracy >= 0.80 and mean confidence >= 0.45. These are assignment demo thresholds, not universal quality standards.

## Demonstrate a blocked candidate

```powershell
python -c "from mlops.evaluate import gate; from mlops.engine import BROKEN_VERSION; print(gate(BROKEN_VERSION)['decision'])"
```

Expected decision: `BLOCK`. The deliberately broken `1.2.0-rc1` model returns `unknown` for every input and must not be deployed.

## Monitoring, alerts and drift

```powershell
python -m mlops.monitor
```

The simulator sends 40 requests: 32 ordinary policy queries and 8 out-of-domain synthetic inputs. Two requests are deliberately marked as errors to exercise the alert path. It writes per-request JSONL telemetry with request ID, model version, status, latency and input features. The summary in `reports/monitoring_report.json` includes error rate, P95 latency, unknown-token ratio shift, drift flag and alert reasons.

## CI, versioning, rollback and recovery

- Semantic versions: baseline `1.0.0`, candidate `1.1.0`, deliberately failing prerelease `1.2.0-rc1`.
- GitHub Actions runs Pytest and the candidate release gate on pushes and pull requests.
- Local release pointer demo:

```powershell
python -m mlops.release
```

The script approves the baseline/candidate, blocks the bad candidate, rolls back to the last known-good version and rechecks recovery. The active version pointer is written to `reports/release_state.json`.

## Reproduce all evidence

```powershell
python -m pytest -q
python -m mlops.evaluate
python -m mlops.monitor
python -m mlops.release
```

Generated reports are stored under `reports/`. MLflow's local tracking database/artifacts are stored under `mlruns/`. Both are reproducible outputs; the checked-in `reports/` folder includes a sample report set generated for this submission.

## Project additions

```text
mlops/
  api.py          FastAPI health and prediction endpoints
  engine.py       versioned local classifier
  evaluate.py     golden-set metrics, MLflow runs and release gate
  monitor.py      request simulation, P95, errors, drift and alerts
  release.py      local approve/block/rollback/recovery demo
data/
  golden_dataset.json
reports/
  evaluation-*.json
  run_comparison.json
  monitoring_report.json
  release-gate-*.json
tests/
  test_mlops.py
.github/workflows/ci.yml
```

## Evidence screenshots

After running the API, open `/docs` and capture:
1. `/mlops/health` expanded with a successful response.
2. `/mlops/predict` expanded with a successful example response.
3. `mlflow ui` showing both experiment runs.
4. The generated monitoring report and release-gate output in the terminal.

Put your own actual screenshots in `evidence/screenshots/`. The repository includes generated JSON reports; it does not pretend that offline previews are screenshots of a live browser.

## Notes / limitations

This is a teaching/demo service. The model is deterministic rules rather than a hosted LLM; it demonstrates model versioning and release discipline without paid inference. The JSONL log and release pointer are local-file implementations, not distributed production monitoring or an atomic deployment controller. For production, use centralized telemetry, durable storage, a model registry, a shared queue and authenticated administrative release controls.
