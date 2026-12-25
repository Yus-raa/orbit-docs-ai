"""Exchange an API key for a short-lived token (the idea behind JWT sign-in)."""
from fastapi import APIRouter, Depends

from ..config import Settings
from ..schemas import TokenOut
from ..security import Caller, make_token, rate_limited, require_role_limited
from .deps import get_settings

router = APIRouter(tags=["auth"])


@router.post("/auth/token", response_model=TokenOut)
def token(caller: Caller = Depends(rate_limited), settings: Settings = Depends(get_settings)):
    """Return a signed JWT for the caller. In production an identity provider does this."""
    return TokenOut(access_token=make_token(settings, caller), expires_in_minutes=settings.jwt_minutes)


@router.get("/me")
def me(caller: Caller = Depends(require_role_limited("reader", "editor", "admin"))):
    """A tiny endpoint that confirms which account and role the token represents."""
    return {"name": caller.name, "role": caller.role}
