"""Recurring templates: amount, name and category checks on create and change."""

from uuid import UUID

import pytest
from conftest import assert_http, seed_account, seed_category, seed_membership, seed_user
from sqlalchemy import select

from app.db.models.membership import MembershipRole
from app.db.models.recurring_template import RecurringTemplate

URL = "/api/v1/recurring-templates/"


def _workspace(db_session, *, role=MembershipRole.OWNER, user=None):
    """A workspace with one category, where `user` (new if not given) has `role`."""
    user = user or seed_user(db_session)
    account = seed_account(db_session)
    seed_membership(db_session, user_id=user.id, account_id=account.id, role=role)
    category = seed_category(db_session, account_id=account.id, name="Bills", emoji="B")
    return user, account, category


def _payload(account, category, **overrides):
    return {
        "account_id": str(account.id),
        "category_id": str(category.id),
        "description": "Monthly bill",
        "name": "Rent",
        "amount": "100.00",
        "anchor_date": "2026-01-01",
        "icon": "home",
        **overrides,
    }


def _create(client, user, payload):
    return client.post(URL, params={"current_user_id": str(user.id)}, json=payload)


def _change(client, user, template_id, body):
    return client.patch(f"{URL}{template_id}", params={"current_user_id": str(user.id)}, json=body)


def _templates_in(db_session, account):
    return db_session.scalars(select(RecurringTemplate).where(RecurringTemplate.account_id == account.id)).all()


# ---------- Amount ----------
@pytest.mark.parametrize("amount", ["0", "-5", "12.345", "100000000"])
def test_create_refuses_bad_amount(client, db_session, amount):
    owner, account, category = _workspace(db_session)

    resp = _create(client, owner, _payload(account, category, amount=amount))

    assert_http(resp, 422)
    assert _templates_in(db_session, account) == []


def test_create_accepts_largest_amount(client, db_session):
    owner, account, category = _workspace(db_session)

    resp = _create(client, owner, _payload(account, category, amount="99999999.99"))

    assert_http(resp, 200)
    assert resp.json()["amount"] == "99999999.99"


@pytest.mark.parametrize("amount", ["0", None])
def test_change_refuses_bad_amount(client, db_session, amount):
    owner, account, category = _workspace(db_session)
    template_id = _create(client, owner, _payload(account, category)).json()["id"]

    resp = _change(client, owner, template_id, {"amount": amount})

    assert_http(resp, 422)


# ---------- Name ----------
@pytest.mark.parametrize("name", ["", "   "])
def test_create_refuses_blank_name(client, db_session, name):
    owner, account, category = _workspace(db_session)

    resp = _create(client, owner, _payload(account, category, name=name))

    assert_http(resp, 422)


def test_create_trims_name(client, db_session):
    owner, account, category = _workspace(db_session)

    resp = _create(client, owner, _payload(account, category, name=" Rent "))

    assert_http(resp, 200)
    assert resp.json()["name"] == "Rent"


@pytest.mark.parametrize("name", ["Rent", " Rent "])
def test_create_refuses_name_taken_in_same_workspace(client, db_session, name):
    owner, account, category = _workspace(db_session)
    assert_http(_create(client, owner, _payload(account, category, name="Rent", icon="home")), 200)

    resp = _create(client, owner, _payload(account, category, name=name, icon="key"))

    assert_http(resp, 409, "RECURRING_TEMPLATE_NAME_TAKEN")
    assert len(_templates_in(db_session, account)) == 1


def test_create_allows_same_name_in_another_workspace(client, db_session):
    owner, account_a, category_a = _workspace(db_session)
    _, account_b, category_b = _workspace(db_session, user=owner)
    assert_http(_create(client, owner, _payload(account_a, category_a, name="Rent", icon="home")), 200)

    resp = _create(client, owner, _payload(account_b, category_b, name="Rent", icon="key"))

    assert_http(resp, 200)


def test_change_refuses_rename_to_taken_name(client, db_session):
    owner, account, category = _workspace(db_session)
    assert_http(_create(client, owner, _payload(account, category, name="Rent", icon="home")), 200)
    gym_id = _create(client, owner, _payload(account, category, name="Gym", icon="dumbbell")).json()["id"]

    resp = _change(client, owner, gym_id, {"name": "Rent"})

    assert_http(resp, 409, "RECURRING_TEMPLATE_NAME_TAKEN")
    saved_name = db_session.scalar(select(RecurringTemplate.name).where(RecurringTemplate.id == UUID(gym_id)))
    assert saved_name == "Gym"


def test_change_accepts_own_unchanged_name(client, db_session):
    owner, account, category = _workspace(db_session)
    template_id = _create(client, owner, _payload(account, category, name="Rent")).json()["id"]

    resp = _change(client, owner, template_id, {"name": "Rent", "amount": "120.00"})

    assert_http(resp, 200)
    assert resp.json()["amount"] == "120.00"


# ---------- Category ----------
def test_create_refuses_category_from_another_workspace(client, db_session):
    owner, account, _ = _workspace(db_session)
    other_account = seed_account(db_session)
    other_category = seed_category(db_session, account_id=other_account.id, name="Other", emoji="O")

    resp = _create(client, owner, _payload(account, other_category))

    assert_http(resp, 404, "EXPENSE_CATEGORY_NOT_FOUND")
    assert _templates_in(db_session, account) == []


def test_change_refuses_category_from_another_workspace(client, db_session):
    owner, account, category = _workspace(db_session)
    other_account = seed_account(db_session)
    other_category = seed_category(db_session, account_id=other_account.id, name="Other", emoji="O")
    template_id = _create(client, owner, _payload(account, category)).json()["id"]

    resp = _change(client, owner, template_id, {"category_id": str(other_category.id)})

    assert_http(resp, 404, "EXPENSE_CATEGORY_NOT_FOUND")
    saved_category_id = db_session.scalar(
        select(RecurringTemplate.category_id).where(RecurringTemplate.id == UUID(template_id))
    )
    assert saved_category_id == category.id


# ---------- Permissions come first ----------
def test_viewer_gets_forbidden_before_name_or_category_errors(client, db_session):
    owner, account, category = _workspace(db_session)
    viewer = seed_user(db_session)
    seed_membership(db_session, user_id=viewer.id, account_id=account.id, role=MembershipRole.VIEWER)
    assert_http(_create(client, owner, _payload(account, category, name="Rent", icon="home")), 200)
    other_account = seed_account(db_session)
    other_category = seed_category(db_session, account_id=other_account.id, name="Other", emoji="O")

    # A taken name and another workspace's category: the Viewer must learn neither.
    resp = _create(client, viewer, _payload(account, other_category, name="Rent", icon="key"))

    assert_http(resp, 403, "RECURRING_TEMPLATE_CREATE_FORBIDDEN")
