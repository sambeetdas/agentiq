"""External invoke API — POST /api/external/invoke
Authenticated via a long-lived API token (Bearer JWT) generated in the UI.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend import schemas
from backend.auth import get_current_user_from_api_token
from backend.database import get_db
from backend.models import AIFeature
from backend.services.invoke_service import run_invoke

router = APIRouter(prefix="/api/external", tags=["external"])


class ExternalInvokeRequest(BaseModel):
    feature_code: str
    user_input: str
    session_id: Optional[str] = None
    user_id: Optional[str] = None


@router.post("/invoke", response_model=schemas.InvokeResponse)
async def external_invoke(
    request: ExternalInvokeRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_from_api_token),
):
    """Invoke a feature from an external system using an API token."""
    feature = db.query(AIFeature).filter(AIFeature.feature_code == request.feature_code).first()
    if not feature:
        raise HTTPException(404, f"Feature with code '{request.feature_code}' not found.")
    return await run_invoke(
        query=request.user_input,
        session_id=request.session_id,
        feature_id=feature.id,
        user=current_user,
        db=db,
    )
