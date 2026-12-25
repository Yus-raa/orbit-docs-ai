"""Reproducible evaluation, MLflow tracking and release-gate commands."""
import json, os, hashlib, statistics, time
from pathlib import Path
from .engine import predict, BASELINE_VERSION, CANDIDATE_VERSION, BROKEN_VERSION

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "golden_dataset.json"
REPORTS = ROOT / "reports"
THRESHOLDS = {"accuracy": 0.75, "macro_f1": 0.70}

def load_cases():
    return json.loads(DATA.read_text(encoding="utf-8"))

def evaluate(version):
    cases = load_cases()
    results = [predict(c["text"], version) for c in cases]
    correct = [r["label"] == c["expected_label"] for r, c in zip(results, cases)]
    accuracy = sum(correct) / len(cases)
    confidence = sum(r["confidence"] for r in results) / len(results)
    labels = sorted({c["expected_label"] for c in cases})
    f1_scores = []
    for label in labels:
        tp = sum(r["label"] == label and c["expected_label"] == label for r, c in zip(results, cases))
        fp = sum(r["label"] == label and c["expected_label"] != label for r, c in zip(results, cases))
        fn = sum(r["label"] != label and c["expected_label"] == label for r, c in zip(results, cases))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1_scores.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    macro_f1 = sum(f1_scores) / len(f1_scores)
    return {"version": version, "dataset_cases": len(cases), "accuracy": round(accuracy, 4),
            "macro_f1": round(macro_f1, 4), "mean_confidence": round(confidence, 4),
            "passed": accuracy >= THRESHOLDS["accuracy"] and macro_f1 >= THRESHOLDS["macro_f1"],
            "dataset_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
            "predictions": [{"id":c["id"],"expected":c["expected_label"],"predicted":r["label"],"correct":r["label"]==c["expected_label"]} for c,r in zip(cases,results)]}

def log_mlflow(result):
    """Log one reproducible run. MLflow is installed from requirements.txt."""
    import mlflow
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "file:./mlruns"))
    mlflow.set_experiment("orbit-docs-mlops")
    with mlflow.start_run(run_name=result["version"]) as run:
        mlflow.log_params({"model_version":result["version"],"dataset_sha256":result["dataset_sha256"],"dataset_cases":result["dataset_cases"],"code_version":"module9-1.0.0"})
        mlflow.log_metrics({"accuracy":result["accuracy"],"macro_f1":result["macro_f1"],"mean_confidence":result["mean_confidence"]})
        REPORTS.mkdir(exist_ok=True)
        artifact = REPORTS / f"evaluation-{result['version'].replace('/','_')}.json"
        artifact.write_text(json.dumps(result,indent=2),encoding="utf-8")
        mlflow.log_artifact(str(artifact))
        return run.info.run_id

def run_all(track=True):
    REPORTS.mkdir(exist_ok=True)
    outputs=[]
    for version in (BASELINE_VERSION, CANDIDATE_VERSION):
        result=evaluate(version)
        if track:
            try: result["mlflow_run_id"]=log_mlflow(result)
            except ImportError: result["mlflow_note"]="Install requirements to enable MLflow tracking"
        outputs.append(result)
    (REPORTS/"run_comparison.json").write_text(json.dumps(outputs,indent=2),encoding="utf-8")
    return outputs

def gate(version):
    result=evaluate(version)
    result["thresholds"]=THRESHOLDS
    result["decision"]="APPROVE" if result["passed"] else "BLOCK"
    REPORTS.mkdir(exist_ok=True)
    (REPORTS/f"release-gate-{version.replace('/','_')}.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result

if __name__ == "__main__":
    for item in run_all(track=True):
        print(item["version"], "accuracy=",item["accuracy"],"confidence=",item["mean_confidence"])
    bad=gate(BROKEN_VERSION)
    print("Deliberately weak candidate:",bad["decision"])
    if bad["passed"]: raise SystemExit("The failing-candidate demonstration unexpectedly passed")
