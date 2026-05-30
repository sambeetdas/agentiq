"""AI Feature management — CRUD for platform features.

GET    /api/features         → list all
POST   /api/features         → create
GET    /api/features/{id}    → get by id
PUT    /api/features/{id}    → update
DELETE /api/features/{id}    → delete
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import AIFeature
from backend.schemas import AIFeatureCreate, AIFeatureOut, AIFeatureUpdate

router = APIRouter(prefix="/api/features", tags=["features"])


@router.get("", response_model=List[AIFeatureOut])
async def list_features(db: Session = Depends(get_db), _=Depends(get_current_user)):
    rows = db.query(AIFeature).order_by(AIFeature.sort_order, AIFeature.id).all()
    return rows


@router.post("", response_model=AIFeatureOut)
async def create_feature(
    data: AIFeatureCreate,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    if db.query(AIFeature).filter(AIFeature.name == data.name).first():
        raise HTTPException(400, f"Feature '{data.name}' already exists.")
    if db.query(AIFeature).filter(AIFeature.feature_code == data.feature_code).first():
        raise HTTPException(400, f"Feature code '{data.feature_code}' already exists.")
    row = AIFeature(**data.model_dump(), is_deletable=True)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/{feature_id}", response_model=AIFeatureOut)
async def get_feature(feature_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = db.query(AIFeature).filter(AIFeature.id == feature_id).first()
    if not row:
        raise HTTPException(404, "Feature not found.")
    return row


@router.put("/{feature_id}", response_model=AIFeatureOut)
async def update_feature(
    feature_id: int,
    data: AIFeatureUpdate,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    row = db.query(AIFeature).filter(AIFeature.id == feature_id).first()
    if not row:
        raise HTTPException(404, "Feature not found.")
    if not row.is_deletable:
        raise HTTPException(403, "System features cannot be modified.")
    if data.feature_code:
        conflict = db.query(AIFeature).filter(
            AIFeature.feature_code == data.feature_code,
            AIFeature.id != feature_id,
        ).first()
        if conflict:
            raise HTTPException(400, f"Feature code '{data.feature_code}' already exists.")
    for field, val in data.model_dump(exclude_none=True).items():
        setattr(row, field, val)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{feature_id}")
async def delete_feature(feature_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = db.query(AIFeature).filter(AIFeature.id == feature_id).first()
    if not row:
        raise HTTPException(404, "Feature not found.")
    if not row.is_deletable:
        raise HTTPException(400, "This feature cannot be deleted.")
    db.delete(row)
    db.commit()
    return {"status": "deleted"}
