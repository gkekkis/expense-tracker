"""Module containign User session functionalities."""

from __future__ import annotations

from typing import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session  # noqa: TCH002

from ..api.core.security import hash_password
from ..db.models.account import Account
from ..db.models.membership import Membership
from ..db.models.user import User
from ..domain.memberships.membership import MembershipRole
from ..errors.errors import UserDoesNotExistError, UserHasNoAccountsError, UserLookupForbiddenError
from ..schemas.user import UserCreate, UserLookupRead
from .audit_log_service import record_audit_log
from .authorization_service import require_account_member


def create_user(session: Session, user_in: UserCreate) -> User:
    password_hash = hash_password(user_in.password) if user_in.password else None
    db_user = User(name=user_in.name, email=user_in.email, status=user_in.status, password_hash=password_hash)

    session.add(db_user)
    session.flush()

    record_audit_log(
        session,
        actor_user_id=None,
        account_id=None,
        action="user.created",
        entity_type="user",
        entity_id=db_user.id,
        after={"status": db_user.status},
    )

    return db_user


def set_user_password(session: Session, user: User, password: str) -> User:
    user.password_hash = hash_password(password)
    session.flush()

    record_audit_log(
        session, actor_user_id=None, account_id=None, action="user.password_set", entity_type="user", entity_id=user.id
    )

    return user


def get_all_users(session: Session) -> Sequence[User]:
    return session.scalars(select(User)).all()


def get_user_by_id(session: Session, user_id: UUID) -> User:
    db_user = session.get(User, user_id)
    if db_user is None:
        raise UserDoesNotExistError(user_id=user_id)
    return db_user


def get_user_by_email(session: Session, email: str) -> User | None:
    # lower() on both sides in Postgres, so the match follows the same rule as the uq_users_email_lower index.
    return session.scalars(select(User).where(func.lower(User.email) == func.lower(email))).first()


def lookup_user_for_account(
    session: Session, account_id: UUID, email: str, current_user_id: UUID
) -> UserLookupRead | None:
    """Find a person to add to a workspace. Only Owners may look up, and only the name comes back."""
    access = require_account_member(session=session, account_id=account_id, user_id=current_user_id)
    if access.membership.role != MembershipRole.OWNER:
        raise UserLookupForbiddenError(user_id=current_user_id, account_id=account_id)

    db_user = get_user_by_email(session=session, email=email)
    if db_user is None:
        return None

    already_member = (
        session.scalar(select(1).where(Membership.account_id == account_id, Membership.user_id == db_user.id))
        is not None
    )
    return UserLookupRead(id=db_user.id, name=db_user.name, already_member=already_member)


def get_accounts_by_id(session: Session, current_user_id: UUID) -> Sequence[Account]:
    # Check if user exists
    db_user = session.get(User, current_user_id)
    if db_user is None:
        raise UserDoesNotExistError(user_id=current_user_id)

    # Get all current user accounts
    current_user_accounts = session.scalars(
        select(Account).join(Membership).where(Membership.user_id == current_user_id)
    ).all()

    if current_user_accounts is None or not len(current_user_accounts):
        raise UserHasNoAccountsError(user_id=current_user_id)

    return current_user_accounts
