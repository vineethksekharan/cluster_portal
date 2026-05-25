from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AppUser, Profile, UserProfile
from ..schemas import UserProfileCreate, UserProfileRead

router = APIRouter(prefix="/user-profiles", tags=["v1:user-profiles"])


@router.get("", response_model=list[UserProfileRead])
def list_user_profiles(
    user_id: int | None = None,
    profile_id: int | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(UserProfile)
    if user_id is not None:
        q = q.filter(UserProfile.user_id == user_id)
    if profile_id is not None:
        q = q.filter(UserProfile.profile_id == profile_id)
    return q.order_by(UserProfile.user_id, UserProfile.profile_id).all()


@router.post("", response_model=UserProfileRead, status_code=status.HTTP_201_CREATED)
def create_user_profile(payload: UserProfileCreate, db: Session = Depends(get_db)):
    if db.get(AppUser, payload.user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if db.get(Profile, payload.profile_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")

    mapping = UserProfile(user_id=payload.user_id, profile_id=payload.profile_id)
    db.add(mapping)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "User is already assigned to this profile",
        )
    db.refresh(mapping)
    return mapping


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_user_profile(
    user_id: int,
    profile_id: int,
    db: Session = Depends(get_db),
):
    mapping = (
        db.query(UserProfile)
        .filter(
            UserProfile.user_id == user_id,
            UserProfile.profile_id == profile_id,
        )
        .one_or_none()
    )
    if mapping is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mapping not found")
    db.delete(mapping)
    db.commit()
