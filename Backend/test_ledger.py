import pytest
from sqlalchemy import text

from database import engine
from ledger import create_account, get_balance


@pytest.fixture
def conn():
    connection = engine.connect()
    transaction = connection.begin()
    yield connection
    transaction.rollback()
    connection.close()


def test_new_account_has_zero_balance(conn):
    anna = create_account(conn, "Anna")
    assert get_balance(conn, anna) == 0


def test_balance_is_the_sum_of_entries(conn):
    anna = create_account(conn, "Anna")
    transfer = conn.execute(
        text("insert into transfers (idempotency_key) values ('t-bal') returning id")
    ).scalar()
    # This test cheats: it writes entries by hand just to check the sum
    for amount in (10000, -2500):
        conn.execute(
            text(
                "insert into ledger_entries (transfer_id, account_id, amount_cents) "
                "values (:t, :a, :amt)"
            ),
            {"t": transfer, "a": anna, "amt": amount},
        )
    assert get_balance(conn, anna) == 7500