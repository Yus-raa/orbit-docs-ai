import json
from fastapi.testclient import TestClient
from aiapi.main import create_app
from aiapi.config import Settings
from mlops.engine import predict, BASELINE_VERSION, CANDIDATE_VERSION, BROKEN_VERSION
from mlops.evaluate import evaluate, gate
from mlops.monitor import simulate
from mlops.release import deploy, rollback, current

def make_client(tmp_path):
    settings=Settings(database_url=f"sqlite:///{tmp_path/'test.db'}",docs_dir=tmp_path/"docs",
                      upload_dir=tmp_path/"uploads",jwt_secret="test-secret-at-least-32-characters-long")
    return TestClient(create_app(settings))

def test_mlops_health(tmp_path):
    with make_client(tmp_path) as c:
        response=c.get("/mlops/health")
        assert response.status_code==200
        assert response.json()["status"]=="ok"

def test_prediction_valid_and_request_id(tmp_path):
    with make_client(tmp_path) as c:
        response=c.post("/mlops/predict",json={"text":"annual leave request"})
        assert response.status_code==200
        assert response.json()["label"]=="leave"
        assert response.json()["request_id"]
        assert response.headers.get("x-request-id")

def test_prediction_invalid_payload(tmp_path):
    with make_client(tmp_path) as c:
        assert c.post("/mlops/predict",json={"text":"x"}).status_code==422

def test_invalid_version_rejected(tmp_path):
    with make_client(tmp_path) as c:
        assert c.post("/mlops/predict",json={"text":"leave policy","version":"99.0"}).status_code==422

def test_golden_dataset_has_at_least_20_cases():
    assert len(evaluate(CANDIDATE_VERSION)["predictions"])>=20

def test_candidate_passes_release_gate():
    assert gate(CANDIDATE_VERSION)["decision"]=="APPROVE"

def test_broken_candidate_is_blocked():
    result=gate(BROKEN_VERSION)
    assert result["decision"]=="BLOCK"
    assert result["accuracy"]==0

def test_baseline_and_candidate_are_reproducible():
    assert evaluate(BASELINE_VERSION)["dataset_sha256"]==evaluate(CANDIDATE_VERSION)["dataset_sha256"]

def test_monitoring_runs_40_requests_and_detects_drift():
    report=simulate()
    assert report["requests"]==40
    assert report["error_rate"]>0
    assert report["drift_detected"] is True
    assert report["alert_triggered"] is True

def test_release_blocks_bad_version_and_rollback_recovers(tmp_path,monkeypatch):
    import mlops.release as release
    state=tmp_path/"release_state.json"
    monkeypatch.setattr(release,"STATE",state)
    good=release.deploy(CANDIDATE_VERSION)
    assert good["deployed"] is True
    bad=release.deploy(BROKEN_VERSION)
    assert bad["deployed"] is False
    assert release.current()==CANDIDATE_VERSION
    rolled=release.rollback()
    assert rolled["active_version"]==BASELINE_VERSION
    assert gate(release.current())["passed"]
