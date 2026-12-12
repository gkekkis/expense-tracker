"""Module containing User Pydantic models."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Optional
from uuid import UUID  # noqa: TCH003

from pydantic import BaseModel, EmailStr, Field, ValidationInfo, field_validator

from ..domain.users.user import UserStatus

Password = Annotated[str, Field(min_length=8, max_length=128)]


class UserCreate(BaseModel):
    name: str
    status: UserStatus = UserStatus.ACTIVE
    email: EmailStr
    password: Password | None = None

    @field_validator("name", mode="before")
    @classmethod
    def non_empty_str(cls, value: Any, info: ValidationInfo) -> str:
        if value is None:
            raise ValueError(f"{info.field_name} must not be empty.")
        try:
            s = str(value)
        except Exception as e:
            raise ValueError(f"{info.field_name} must be a string. Got type {type(value)}.") from e

        s = s.strip()
        if not s:
            raise ValueError(f"{info.field_name} must not be blank.")

        return s


class UserPasswordSet(BaseModel):
    email: EmailStr
    password: Password


class UserLookupRequest(BaseModel):
    email: EmailStr


class UserLookupRead(BaseModel):
    """What an Owner sees when adding someone: the name only. The id is needed to create the membership."""

    id: UUID
    name: str
    already_member: bool


class UserRead(BaseModel):
    id: UUID
    name: str
    email: Optional[EmailStr] = None
    status: UserStatus
    created_at: datetime

    model_config = {"from_attributes": True}
