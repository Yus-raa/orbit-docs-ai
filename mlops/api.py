"""FastAPI endpoints for versioned AI predictions and service health."""
import json, logging, time, uuid
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from .engine import predict, BASELINE_VERSION, CANDIDATE_VERSION, BROKEN_VERSION, input_features

router=APIRouter(prefix="/mlops",tags=["MLOps service"])
log=logging.getLogger("mlops")
ROOT=Path(__file__).resolve().parents[1]
LOG_PATH=ROOT/"reports"/"request_metrics.jsonl"

class PredictionIn(BaseModel):
    text: str = Field(min_length=3,max_length=1000)
    version: str = Field(default=CANDIDATE_VERSION,pattern=r"^(1\.0\.0|1\.1\.0|1\.2\.0-rc1)$")

class PredictionOut(BaseModel):
    request_id: str
    model_version: str
    label: str
    confidence: float
    status: str

@router.get("/health")
def mlops_health():
    return {"status":"ok","service":"orbit-ai","baseline_version":BASELINE_VERSION,"candidate_version":CANDIDATE_VERSION}

@router.post("/predict",response_model=PredictionOut)
def mlops_predict(body:PredictionIn,request:Request):
    rid=getattr(request.state,"request_id",uuid.uuid4().hex)
    started=time.perf_counter()
    try:
        result=predict(body.text,body.version)
        status="success"
        return PredictionOut(request_id=rid,model_version=result["version"],label=result["label"],
                             confidence=result["confidence"],status=status)
    finally:
        elapsed=(time.perf_counter()-started)*1000
        row={"request_id":rid,"model_version":body.version,"status":"success",
             "latency_ms":round(elapsed,3),"features":input_features(body.text)}
        LOG_PATH.parent.mkdir(exist_ok=True)
        with LOG_PATH.open("a",encoding="utf-8") as f: f.write(json.dumps(row)+"\n")
        log.info("prediction request_id=%s model_version=%s status=success latency_ms=%.3f",rid,body.version,elapsed)
