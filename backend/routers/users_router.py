# User management endpoints - admin only.

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.auth import get_password_hash, require_admin
from backend.database import get_db
from backend.models import User
from backend.schemas import UserOut

router = APIRouter(prefix="/api/users", tags=["users"])


class UserCreate(BaseModel):
    email: str
    full_name: str
    password: str
    role: str = "Consultant"


@router.get("", response_model=List[UserOut])
async def list_users(db: Session = Depends(get_db), _=Depends(require_admin)):
    return db.query(User).order_by(User.id).all()


@router.post("", response_model=UserOut, status_code=201)
async def create_user(data: UserCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(400, "Email already in use.")
    if data.role not in ("Consultant", "Administrator"):
        raise HTTPException(400, "Role must be 'Consultant' or 'Administrator'.")
    user = User(
        email=data.email.strip(),
        full_name=data.full_name.strip(),
        role=data.role,
        hashed_password=get_password_hash(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    if admin.id == user_id:
        raise HTTPException(400, "You cannot delete your own account.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found.")
    db.delete(user)
    db.commit()
