import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from database import engine


@pytest.fixture
def conn():
    """Each test runs inside a transaction that is rolled back at the end,
    so the tests never leave data behind in your database."""
    connection = engine.connect()
    transaction = connection.begin()
    yield connection
    transaction.rollback()
    connection.close()


def make_account(conn, name):
    return conn.execute(
        text("insert into accounts (name) values (:name) returning id"),
        {"name": name},
    ).scalar()


def make_transfer(conn, key):
    return conn.execute(
        text("insert into transfers (idempotency_key) values (:key) returning id"),
        {"key": key},
    ).scalar()


def make_entry(conn, transfer_id, account_id, amount_cents):
    conn.execute(
        text(
            "insert into ledger_entries (transfer_id, account_id, amount_cents) "
            "values (:t, :a, :amt)"
        ),
        {"t": transfer_id, "a": account_id, "amt": amount_cents},
    )


def test_transfer_entries_sum_to_zero(conn):
    anna = make_account(conn, "Anna")
    bob = make_account(conn, "Bob")
    transfer = make_transfer(conn, "key-1")
    make_entry(conn, transfer, anna, -5000)  # €50 leaves Anna
    make_entry(conn, transfer, bob, 5000)  # €50 arrives at Bob

    total = conn.execute(
        text("select sum(amount_cents) from ledger_entries where transfer_id = :t"),
        {"t": transfer},
    ).scalar()
    assert total == 0


def test_duplicate_idempotency_key_is_rejected(conn):
    make_transfer(conn, "same-key")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():  # a savepoint, so the failure stays contained
            make_transfer(conn, "same-key")


def test_zero_amount_entry_is_rejected(conn):
    anna = make_account(conn, "Anna")
    transfer = make_transfer(conn, "key-2")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            make_entry(conn, transfer, anna, 0)


def test_entry_for_missing_account_is_rejected(conn):
    transfer = make_transfer(conn, "key-3")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            make_entry(conn, transfer, 999999999, 100)