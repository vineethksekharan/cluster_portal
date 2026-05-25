import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AppUser
from ..schemas import AppUserCreate, AppUserRead, AppUserUpdate

router = APIRouter(prefix="/app-users", tags=["v1:app-users"])


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


@router.get("", response_model=list[AppUserRead])
def list_app_users(db: Session = Depends(get_db)):
    return db.query(AppUser).order_by(AppUser.username).all()


@router.get("/{user_id}", response_model=AppUserRead)
def get_app_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(AppUser, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


@router.post("", response_model=AppUserRead, status_code=status.HTTP_201_CREATED)
def create_app_user(payload: AppUserCreate, db: Session = Depends(get_db)):
    user = AppUser(username=payload.username, password_hash=_hash(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"User '{payload.username}' already exists",
        )
    db.refresh(user)
    return user


@router.put("/{user_id}", response_model=AppUserRead)
def update_app_user_password(
    user_id: int,
    payload: AppUserUpdate,
    db: Session = Depends(get_db),
):
    user = db.get(AppUser, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    user.password_hash = _hash(payload.password)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_app_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(AppUser, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    db.delete(user)
    db.commit()
