"""Operator commands for user accounts. Public sign-up is closed, so this is the only way to add a user.

    uv run python -m app.user_admin create --email alex@example.com --name "Alex"
    uv run python -m app.user_admin set-password --email alex@example.com

Both commands ask for the password without showing it, so it never ends up in the shell history.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.orm import Session  # noqa: TCH002

from .db.models.user import User  # noqa: TCH001
from .db.session import SessionLocal
from .schemas.user import UserCreate, UserPasswordSet
from .services.user_service import create_user, get_user_by_email, set_user_password


class UserAdminError(Exception):
    """A problem the operator can fix; the message says what went wrong."""


def _describe(exc: ValidationError) -> str:
    # Only field names and messages: str(exc) would echo the input, including the password.
    return "; ".join(f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors())


def create(session: Session, *, email: str, name: str, password: str) -> User:
    try:
        user_in = UserCreate(email=email, name=name, password=password)
    except ValidationError as exc:
        raise UserAdminError(_describe(exc)) from exc

    if get_user_by_email(session=session, email=str(user_in.email)) is not None:
        raise UserAdminError("A user with this email already exists. Use set-password to change their password.")

    user = create_user(session=session, user_in=user_in)
    session.commit()
    return user


def set_password(session: Session, *, email: str, password: str) -> User:
    try:
        data = UserPasswordSet(email=email, password=password)
    except ValidationError as exc:
        raise UserAdminError(_describe(exc)) from exc

    user = get_user_by_email(session=session, email=str(data.email))
    if user is None:
        raise UserAdminError("No user has this email.")

    set_user_password(session=session, user=user, password=data.password)
    session.commit()
    return user


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app.user_admin", description="Manage user accounts.")
    commands = parser.add_subparsers(dest="command", required=True)

    create_parser = commands.add_parser("create", help="Create a user who can sign in.")
    create_parser.add_argument("--email", required=True)
    create_parser.add_argument("--name", required=True)

    password_parser = commands.add_parser("set-password", help="Set or reset a user's password.")
    password_parser.add_argument("--email", required=True)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    password = getpass.getpass("New password: ")
    if getpass.getpass("Repeat the password: ") != password:
        print("The passwords do not match. Nothing was changed.", file=sys.stderr)
        return 1

    session = SessionLocal()
    try:
        if args.command == "create":
            user = create(session, email=args.email, name=args.name, password=password)
            print(f"Created {user.email}. They can sign in now.")
        else:
            user = set_password(session, email=args.email, password=password)
            print(f"Password set for {user.email}.")
    except UserAdminError as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        session.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
