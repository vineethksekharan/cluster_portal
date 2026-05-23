"""HTTP Basic authentication and role-based authorization.

Users are loaded from application.properties (via app/config.py) and are
NOT stored in the database.
"""
import logging
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from .config import settings
from .constants import ROLE_ADMIN

logger = logging.getLogger("cluster_portal.auth")

security = HTTPBasic()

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

    return {"username": credentials.username, "role": user["role"]}


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges are required to edit clusters.",
        )
    return user
