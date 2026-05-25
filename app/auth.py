import logging
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from .config import settings
from .constants import PROFILE_ADMIN
from .database import SessionLocal
from .models import AppUser, Profile, UserProfile

logger = logging.getLogger("cluster_portal.auth")

security = HTTPBasic()


def _profiles_for(username: str) -> list[str]:
    with SessionLocal() as session:
        rows = (
            session.query(Profile.profile_name)
            .join(UserProfile, UserProfile.profile_id == Profile.profile_id)
            .join(AppUser, AppUser.user_id == UserProfile.user_id)
            .filter(AppUser.username == username)
            .all()
        )
    return [name for (name,) in rows]


def get_current_user(
    credentials: HTTPBasicCredentials = Depends(security),
) -> dict:
    user = settings.users.get(credentials.username)

    expected_password = user["password"] if user else ""
    password_ok = secrets.compare_digest(
        credentials.password.encode("utf-8"),
        expected_password.encode("utf-8"),
    )

    if not user or not password_ok:
        logger.warning("Failed login attempt for user '%s'", credentials.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Basic"},
        )

    profiles = _profiles_for(credentials.username)
    return {
        "username": credentials.username,
        "profiles": profiles,
        "is_admin": PROFILE_ADMIN in profiles,
    }


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if not user["is_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges are required to edit clusters.",
        )
    return user
