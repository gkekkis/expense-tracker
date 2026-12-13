"""Module containing RecurringTemplate Pydantic models."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from ..domain.currencies.currency import Currency
from ..domain.frequency_type import FrequencyType


def _non_empty_str(value: Any, info: ValidationInfo) -> str:
    """Same rule as `UserCreate.name`: refuse null, trim spaces, refuse blank."""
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


class RecurringTemplateCreate(BaseModel):
    account_id: UUID
    category_id: UUID
    description: str
    name: str
    # Matches the column, Numeric(10, 2): nothing is ever rounded or overflows when saved.
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    currency: Currency = Currency.EUR
    frequency: FrequencyType = FrequencyType.MONTHLY
    anchor_date: date
    icon: str
    is_active: bool = True
    # NEW: Responsibility Logic
    global_event_id: UUID | None = None
    personal_responsibility_factor: Decimal | None = Field(None, ge=0, le=1)

    @field_validator("name", mode="before")
    @classmethod
    def non_empty_name(cls, value: Any, info: ValidationInfo) -> str:
        return _non_empty_str(value, info)


class RecurringTemplateUpdate(BaseModel):
    # PATCH model: a field left out means "don't change it".
    category_id: UUID | None = None
    description: str | None = None
    name: str | None = None
    amount: Decimal | None = Field(None, gt=0, max_digits=10, decimal_places=2)
    currency: Currency | None = None
    frequency: FrequencyType | None = None
    anchor_date: date | None = None
    icon: str | None = None
    is_active: bool | None = None
    global_event_id: UUID | None = None
    personal_responsibility_factor: Decimal | None = Field(None, ge=0, le=1)

    # Validators only run on fields that were sent, so an explicit null is refused
    # while leaving the field out still works.
    @field_validator("name", mode="before")
    @classmethod
    def non_empty_name(cls, value: Any, info: ValidationInfo) -> str:
        return _non_empty_str(value, info)

    @field_validator("amount", mode="before")
    @classmethod
    def amount_not_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("amount must not be null.")
        return value


class RecurringTemplateRead(BaseModel):
    id: UUID
    account_id: UUID
    category_id: UUID
    created_by_user_id: UUID | None = None

    description: str
    name: str
    amount: Decimal
    currency: Currency
    frequency: FrequencyType
    anchor_date: date
    next_occurrence_date: date
    is_active: bool
    icon: str

    global_event_id: UUID | None = None
    personal_responsibility_factor: Decimal | None = None

    model_config = {"from_attributes": True}
