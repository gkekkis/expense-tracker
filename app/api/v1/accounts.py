from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...schemas.account import AccountCreate, AccountRead, AccountUpdate
from ...schemas.category import CategoryRead
from ...schemas.expense import ExpenseRead
from ...schemas.membership import MembershipRead
from ...schemas.recurring_template import RecurringTemplateRead
from ...schemas.user import UserLookupRead, UserLookupRequest
from ...services.accounts.account_service import (
    create_account,
    get_account_by_id,
    get_account_expenses_by_id,
    get_account_memberships_by_id,
    get_all_accounts,
    update_account_by_id,
)
from ...services.category_service import get_categories_by_account
from ...services.expense_service import get_recurring_templates_by_account
from ...services.user_service import lookup_user_for_account
from ..dependencies import get_current_user_id, get_db

router = APIRouter(prefix="/accounts", tags=["accounts"])


CurrentUser = Annotated[UUID, Depends(get_current_user_id)]
Db = Annotated[Session, Depends(get_db)]


@router.post("/", response_model=AccountRead)
def create_account_endpoint(account_in: AccountCreate, current_user_id: CurrentUser, db: Db) -> AccountRead:
    db_account = create_account(session=db, account_in=account_in, current_user_id=current_user_id)
    db.commit()
    db.refresh(db_account)
    return db_account


@router.get("/", response_model=list[AccountRead])
def get_all_accounts_endpoint(current_user_id: CurrentUser, db: Db) -> list[AccountRead]:
    db_accounts = get_all_accounts(session=db, current_user_id=current_user_id)
    return db_accounts


@router.get("/{account_id}", response_model=AccountRead)
def get_account_by_id_endpoint(account_id: UUID, current_user_id: CurrentUser, db: Db) -> AccountRead:
    db_account = get_account_by_id(session=db, account_id=account_id, current_user_id=current_user_id)
    return db_account


@router.get("/{account_id}/memberships", response_model=list[MembershipRead])
def get_account_memberships_by_id_endpoint(
    account_id: UUID, current_user_id: CurrentUser, db: Db
) -> list[MembershipRead]:
    all_account_memberships = get_account_memberships_by_id(
        session=db, account_id=account_id, current_user_id=current_user_id
    )

    return all_account_memberships


@router.post("/{account_id}/user-lookup", response_model=UserLookupRead | None)
def lookup_user_endpoint(
    account_id: UUID, lookup_in: UserLookupRequest, current_user_id: CurrentUser, db: Db
) -> UserLookupRead | None:
    # POST so the email stays out of URLs and server access logs.
    return lookup_user_for_account(
        session=db, account_id=account_id, email=str(lookup_in.email), current_user_id=current_user_id
    )


@router.get("/{account_id}/expenses", response_model=list[ExpenseRead])
def get_account_expenses_by_id_endpoint(account_id: UUID, current_user_id: CurrentUser, db: Db) -> list[ExpenseRead]:
    all_account_expenses = get_account_expenses_by_id(
        session=db, account_id=account_id, current_user_id=current_user_id
    )

    return all_account_expenses


@router.get("/{account_id}/categories", response_model=list[CategoryRead])
def get_account_categories_endpoint(account_id: UUID, current_user_id: CurrentUser, db: Db) -> list[CategoryRead]:
    return get_categories_by_account(session=db, account_id=account_id, current_user_id=current_user_id)


@router.patch("/{account_id}", response_model=AccountRead)
def update_account_by_id_endpoint(
    account_id: UUID, account_update: AccountUpdate, current_user_id: CurrentUser, db: Db
) -> AccountRead:
    updated_account = update_account_by_id(
        session=db,
        account_id=account_id,
        current_user_id=current_user_id,
        name=account_update.name,
        status=account_update.status,
    )

    db.commit()
    db.refresh(updated_account)

    return updated_account


@router.get("/{account_id}/recurring-templates", response_model=list[RecurringTemplateRead])
def get_recurring_templates_by_account_endpoint(
    account_id: UUID, current_user_id: CurrentUser, db: Db
) -> list[RecurringTemplateRead]:
    """List recurring templates for an account (preferred path)."""
    return list(get_recurring_templates_by_account(session=db, account_id=account_id, current_user_id=current_user_id))


# Backwards-compatible alias (deprecated): keep to avoid breaking existing clients.
@router.get("/accounts/{account_id}/recurring-templates", response_model=list[RecurringTemplateRead])
def get_recurring_templates_by_account_endpoint_alias(
    account_id: UUID, current_user_id: CurrentUser, db: Db
) -> list[RecurringTemplateRead]:
    return list(get_recurring_templates_by_account(session=db, account_id=account_id, current_user_id=current_user_id))
