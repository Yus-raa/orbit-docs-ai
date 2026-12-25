"""Liveness (/health) and readiness (/ready) endpoints. No authentication: platforms call them."""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..config import Settings
from ..db import db_ok, get_session
from ..schemas import HealthOut
from .deps import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(settings: Settings = Depends(get_settings)):
    """Is the process alive? Deliberately trivial: no database, no model call."""
    return {"status": "ok", "version": settings.version}


@router.get("/ready")
def ready(settings: Settings = Depends(get_settings), session: Session = Depends(get_session)):
    """Can we serve traffic right now? Checks the database and the configuration."""
    # Readiness checks the database dependency before traffic is accepted.
    database_ready = db_ok(session)
    checks = {"database": database_ready, "provider": settings.llm_provider}
    if not database_ready:
        return JSONResponse(status_code=503, content={"status": "not_ready", "checks": checks})
    return {"status": "ready", "checks": checks}
