"""Invoke controller — POST /api/invoke"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend import schemas
from backend.auth import get_current_user
from backend.database import get_db
from backend.services.invoke_service import run_invoke

router = APIRouter(prefix="/api/invoke", tags=["invoke"])


@router.post("", response_model=schemas.InvokeResponse)
async def invoke_agent(
    request: schemas.InvokeRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await run_invoke(
        query=request.query,
        session_id=request.session_id,
        feature_id=request.feature_id,
        user=current_user,
        db=db,
    )
