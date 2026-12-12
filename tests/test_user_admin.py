import pytest
from conftest import assert_http
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import user_admin
from app.db.models.audit_log import AuditLog
from app.db.models.user import User
from app.domain.users.user import UserStatus
from app.user_admin import UserAdminError

PASSWORD = "first-password-123"
NEW_PASSWORD = "second-password-456"


def _login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_public_user_creation_is_closed(client, db_session):
    resp = client.post(
        "/api/v1/users/", json={"name": "Stranger", "email": "stranger@example.com", "password": PASSWORD}
    )

    assert_http(resp, 405)
    assert db_session.scalars(select(User).where(User.email == "stranger@example.com")).first() is None


def test_create_makes_a_user_who_can_sign_in(client, db_session):
    user = user_admin.create(db_session, email="alex@example.com", name="Alex", password=PASSWORD)

    assert_http(_login(client, "alex@example.com", PASSWORD), 200)
    audit = db_session.scalars(select(AuditLog).where(AuditLog.entity_id == user.id)).one()
    assert audit.action == "user.created"
    assert "password" not in str(audit.after)


def test_create_refuses_an_existing_email(db_session):
    user_admin.create(db_session, email="alex@example.com", name="Alex", password=PASSWORD)

    with pytest.raises(UserAdminError, match="already exists"):
        user_admin.create(db_session, email="alex@example.com", name="Other", password=PASSWORD)


def test_create_refuses_an_email_that_differs_only_in_capitals(db_session):
    user_admin.create(db_session, email="alex@example.com", name="Alex", password=PASSWORD)

    with pytest.raises(UserAdminError, match="already exists"):
        user_admin.create(db_session, email="Alex@Example.com", name="Other", password=PASSWORD)


def test_database_refuses_emails_that_differ_only_in_capitals(db_session):
    db_session.add(User(name="Alex", email="alex@example.com", status=UserStatus.ACTIVE))
    db_session.flush()

    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(User(name="Other", email="ALEX@example.com", status=UserStatus.ACTIVE))
        db_session.flush()


def test_create_refuses_a_short_password_without_echoing_it(db_session):
    with pytest.raises(UserAdminError) as exc_info:
        user_admin.create(db_session, email="alex@example.com", name="Alex", password="short7!")

    assert "password" in str(exc_info.value)
    assert "short7!" not in str(exc_info.value)


def test_set_password_replaces_the_old_password(client, db_session):
    user = user_admin.create(db_session, email="alex@example.com", name="Alex", password=PASSWORD)

    user_admin.set_password(db_session, email="alex@example.com", password=NEW_PASSWORD)

    assert_http(_login(client, "alex@example.com", PASSWORD), 401)
    assert_http(_login(client, "alex@example.com", NEW_PASSWORD), 200)
    actions = db_session.scalars(select(AuditLog.action).where(AuditLog.entity_id == user.id)).all()
    assert "user.password_set" in actions


def test_set_password_refuses_an_unknown_email(db_session):
    with pytest.raises(UserAdminError, match="No user"):
        user_admin.set_password(db_session, email="nobody@example.com", password=NEW_PASSWORD)


def test_main_creates_a_user_from_the_command_line(client, db_session, monkeypatch, capsys):
    monkeypatch.setattr(user_admin.getpass, "getpass", lambda prompt: PASSWORD)
    monkeypatch.setattr(user_admin, "SessionLocal", lambda: db_session)

    exit_code = user_admin.main(["create", "--email", "alex@example.com", "--name", "Alex"])

    assert exit_code == 0
    assert "Created alex@example.com" in capsys.readouterr().out
    assert_http(_login(client, "alex@example.com", PASSWORD), 200)


def test_main_stops_when_the_passwords_do_not_match(db_session, monkeypatch, capsys):
    answers = iter([PASSWORD, NEW_PASSWORD])
    monkeypatch.setattr(user_admin.getpass, "getpass", lambda prompt: next(answers))
    monkeypatch.setattr(user_admin, "SessionLocal", lambda: db_session)

    exit_code = user_admin.main(["set-password", "--email", "alex@example.com"])

    assert exit_code == 1
    assert "do not match" in capsys.readouterr().err


def test_main_reports_operator_errors(db_session, monkeypatch, capsys):
    monkeypatch.setattr(user_admin.getpass, "getpass", lambda prompt: NEW_PASSWORD)
    monkeypatch.setattr(user_admin, "SessionLocal", lambda: db_session)

    exit_code = user_admin.main(["set-password", "--email", "nobody@example.com"])

    assert exit_code == 1
    assert "No user has this email." in capsys.readouterr().err
