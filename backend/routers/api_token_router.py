"""API token management — GET/POST /api/token
Users generate a long-lived JWT API key to call /api/external/invoke from external systems.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend import models
from backend.auth import create_api_token, get_current_user
from backend.database import get_db

router = APIRouter(prefix="/api/token", tags=["api-token"])


class ApiTokenOut(BaseModel):
    token: str
    created_at: str


@router.get("", response_model=ApiTokenOut | None)
async def get_api_token(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return the current user's API token metadata (the raw token is NOT stored; re-generate to get a new one)."""
    row = (
        db.query(models.UserApiToken)
        .filter(models.UserApiToken.user_id == current_user.id)
        .order_by(models.UserApiToken.created_at.desc())
        .first()
    )
    if not row:
        return None
    # We can't return the original token (not stored). Return a sentinel so the UI knows one exists.
    return ApiTokenOut(token="__exists__", created_at=str(row.created_at))


@router.post("/generate", response_model=ApiTokenOut)
async def generate_api_token(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Generate (or regenerate) the API token for the current user.
    The previous token is revoked immediately.
    """
    # Revoke all existing tokens for this user
    db.query(models.UserApiToken).filter(
        models.UserApiToken.user_id == current_user.id
    ).delete()

    token_str, jti = create_api_token(current_user)
    row = models.UserApiToken(user_id=current_user.id, token_jti=jti)
    db.add(row)
    db.commit()
    db.refresh(row)

    return ApiTokenOut(token=token_str, created_at=str(row.created_at))
