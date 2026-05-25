from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9 _.-]+$"


class ClusterCreate(BaseModel):
    cluster_name: str = Field(
        ..., min_length=1, max_length=100, pattern=_IDENTIFIER_PATTERN
    )


class ClusterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cluster_id: int
    cluster_name: str
    created_at: datetime
    updated_at: datetime


class ClusterNodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cluster_id: int
    node_count: int
    last_updated_user_id: int | None
    created_at: datetime
    updated_at: datetime


class ClusterNodeHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    history_id: int
    cluster_id: int
    previous_count: int | None
    new_count: int
    edited_by_user_id: int | None
    edited_at: datetime


class AppUserCreate(BaseModel):
    username: str = Field(
        ..., min_length=1, max_length=100, pattern=_IDENTIFIER_PATTERN
    )
    password: str = Field(..., min_length=1, max_length=72)  # bcrypt cap


class AppUserUpdate(BaseModel):
    password: str = Field(..., min_length=1, max_length=72)


class AppUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    username: str
    created_at: datetime
    updated_at: datetime


class ProfileCreate(BaseModel):
    profile_name: str = Field(
        ..., min_length=1, max_length=100, pattern=_IDENTIFIER_PATTERN
    )


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    profile_id: int
    profile_name: str
    created_at: datetime
    updated_at: datetime


class UserProfileCreate(BaseModel):
    user_id: int
    profile_id: int


class UserProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    profile_id: int
    created_at: datetime
    updated_at: datetime
