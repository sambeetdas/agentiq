"""History controller â€” GET/DELETE /api/history

Manages persisted query records for the current user.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.auth import get_current_user
from backend.database import get_db

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=schemas.QueryHistoryResponse)
async def list_history(
    search: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    feature_id: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    q = db.query(models.QueryRecord).filter(
        models.QueryRecord.user_id == current_user.id
    )
    if feature_id is not None:
        q = q.filter(models.QueryRecord.feature_id == feature_id)
    if search:
        q = q.filter(models.QueryRecord.query.ilike(f"%{search}%"))
    if status and status != "All":
        q = q.filter(models.QueryRecord.status == status)
    if date_from:
        q = q.filter(models.QueryRecord.created_at >= datetime.strptime(date_from, "%Y-%m-%d"))
    if date_to:
        q = q.filter(models.QueryRecord.created_at <= datetime.strptime(date_to, "%Y-%m-%d"))

    total = q.count()
    items = (
        q.order_by(models.QueryRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{record_id}", response_model=schemas.QueryRecordOut)
async def get_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    rec = db.query(models.QueryRecord).filter(
        models.QueryRecord.id == record_id,
        models.QueryRecord.user_id == current_user.id,
    ).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    return rec


@router.delete("/{record_id}")
async def delete_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    rec = db.query(models.QueryRecord).filter(
        models.QueryRecord.id == record_id,
        models.QueryRecord.user_id == current_user.id,
    ).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(rec)
    db.commit()
    return {"message": "deleted"}
