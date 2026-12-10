import pytest

from database import engine
from ledger import (
    IdempotencyKeyAlreadyUsed,
    InsufficientFunds,
    create_account,
    get_balance,
    record_transfer,
)


@pytest.fixture
def conn():
    connection = engine.connect()
    transaction = connection.begin()
    yield connection
    transaction.rollback()
    connection.close()


@pytest.fixture
def accounts(conn):
    """A bank (can go negative) that gives Anna €100, plus an empty Bob."""
    bank = create_account(conn, "Bank", allownegative=True)
    anna = create_account(conn, "Anna")
    bob = create_account(conn, "Bob")
    record_transfer(conn, bank, anna, 10000, "fund-anna")
    return bank, anna, bob


def test_transfer_moves_money(conn, accounts):
    bank, anna, bob = accounts
    record_transfer(conn, anna, bob, 5000, "t1")
    assert get_balance(conn, anna) == 5000
    assert get_balance(conn, bob) == 5000


def test_retry_with_same_key_moves_money_once(conn, accounts):
    bank, anna, bob = accounts
    first = record_transfer(conn, anna, bob, 5000, "t2")
    second = record_transfer(conn, anna, bob, 5000, "t2")  # the retry
    assert first["replayed"] is False
    assert second["replayed"] is True
    assert second["transfer_id"] == first["transfer_id"]
    assert get_balance(conn, anna) == 5000  # not 0
    assert get_balance(conn, bob) == 5000  # not 10000


def test_same_key_with_different_amount_is_rejected(conn, accounts):
    bank, anna, bob = accounts
    record_transfer(conn, anna, bob, 5000, "t3")
    with pytest.raises(IdempotencyKeyAlreadyUsed):
        record_transfer(conn, anna, bob, 9999, "t3")


def test_cannot_overspend(conn, accounts):
    bank, anna, bob = accounts
    with pytest.raises(InsufficientFunds):
        record_transfer(conn, anna, bob, 10001, "t4")
    assert get_balance(conn, anna) == 10000  # nothing changed
    assert get_balance(conn, bob) == 0


def test_bank_account_can_go_negative(conn, accounts):
    bank, anna, bob = accounts
    assert get_balance(conn, bank) == -10000


def test_zero_amount_is_rejected(conn, accounts):
    bank, anna, bob = accounts
    with pytest.raises(ValueError):
        record_transfer(conn, anna, bob, 0, "t5")


def test_sending_to_yourself_is_rejected(conn, accounts):
    bank, anna, bob = accounts
    with pytest.raises(ValueError):
        record_transfer(conn, anna, anna, 100, "t6")