"""Request telemetry and synthetic drift demonstration."""
import json, math, random, statistics, time, uuid
from pathlib import Path
from .engine import predict, input_features, CANDIDATE_VERSION

ROOT=Path(__file__).resolve().parents[1]
REPORTS=ROOT/"reports"
LOG=REPORTS/"request_metrics.jsonl"

def record(text, version=CANDIDATE_VERSION, force_error=False):
    started=time.perf_counter()
    result=predict(text,version)
    status=500 if force_error else 200
    latency=(time.perf_counter()-started)*1000
    row={"request_id":uuid.uuid4().hex,"model_version":version,"status":status,"latency_ms":round(latency,3),
         "features":input_features(text),"predicted_label":result["label"]}
    REPORTS.mkdir(exist_ok=True)
    with LOG.open("a",encoding="utf-8") as f: f.write(json.dumps(row)+"\n")
    return row

def percentile95(values):
    vals=sorted(values)
    return round(vals[max(0,math.ceil(.95*len(vals))-1)],3) if vals else 0.0

def simulate():
    if LOG.exists(): LOG.unlink()
    normal=["annual leave request","password security help","travel expense receipt","remote work policy",
            "wifi laptop support","new employee onboarding","health insurance benefits","workplace conduct"]
    drift=["quantum nebula orchestration","zorbly flanter wex","unknown telemetry vectors","plim plam glorp"]
    rows=[]
    for i in range(40):
        text=normal[i%len(normal)] if i<32 else drift[i%len(drift)]
        rows.append(record(text,force_error=(i in (7,29))))
    lat=[r["latency_ms"] for r in rows]
    errors=sum(r["status"]>=400 for r in rows)
    # Compare the unknown-token ratio in the last 8 requests with the first 32.
    base=sum(r["features"]["unknown_token_ratio"] for r in rows[:32])/32
    current=sum(r["features"]["unknown_token_ratio"] for r in rows[32:])/8
    drift_detected=current-base > 0.25
    report={"requests":len(rows),"error_count":errors,"error_rate":round(errors/len(rows),4),
            "p95_latency_ms":percentile95(lat),"baseline_unknown_ratio":round(base,3),
            "current_unknown_ratio":round(current,3),"drift_detected":drift_detected,
            "alert_triggered":errors/len(rows)>0.03 or drift_detected,
            "alert_reasons":[x for x,yes in [("error rate above 3%",errors/len(rows)>0.03),("input drift detected",drift_detected)] if yes]}
    (REPORTS/"monitoring_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

if __name__=="__main__": print(json.dumps(simulate(),indent=2))
