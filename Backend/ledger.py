from sqlalchemy import text

class InsufficientFunds(Exception):
    pass

class IdempotencyKeyAlreadyUsed(Exception):
    pass

class AccountNotFound(Exception):
    pass

def create_account(conn, name, currency="EUR", allownegative=False):
    """Create an account and return its id."""
    return conn.execute(
        text(
            "insert into accounts (name, currency, allownegative) "
            "values (:name, :currency, :allownegative) returning id"
        ),
        {"name": name, "currency": currency, "allownegative": allownegative},
    ).scalar()


def get_balance(conn, account_id):
    """Balance in cents = the total of all the account's entries."""
    return conn.execute(
        text(
            "select cast(coalesce(sum(amount_cents), 0) as bigint) "
            "from ledger_entries where account_id = :id"
        ),
        {"id": account_id},
    ).scalar()


def _find_transfer(conn, key):
    """Look up an earlier transfer by its idempotency key."""
    transfer = conn.execute(
        text("select id from transfers where idempotency_key = :key"),
        {"key": key},
    ).first()
    if transfer is None:
        return None
    rows = conn.execute(
        text(
            "select account_id, amount_cents from ledger_entries "
            "where transfer_id = :t"
        ),
        {"t": transfer.id},
    ).all()
    sender = next((r for r in rows if r.amount_cents < 0), None)
    receiver = next((r for r in rows if r.amount_cents > 0), None)
    if sender is None or receiver is None:
        raise IdempotencyKeyAlreadyUsed("Earlier transfer with this key is incomplete")
    return {
        "transfer_id": transfer.id,
        "from_account": sender.account_id,
        "to_account": receiver.account_id,
        "amount_cents": receiver.amount_cents,
    }


def record_transfer(conn, from_account, to_account, amount_cents, idempotency_key):
    """Move money from one account to another, safely.

    Call it inside `with engine.begin() as conn:` so that everything is saved
    together, or nothing is saved if an error happens.
    """
    # 1. Reject bad requests
    if amount_cents <= 0:
        raise ValueError("Amount must be above zero")
    if from_account == to_account:
        raise ValueError("Sender and receiver must be different accounts")

    # 2. Lock the sender's row. If two transfers try to spend from the same
    #    account at once, the second one waits here until the first is done.
    sender = conn.execute(
        text("select allownegative from accounts where id = :id for no key update"),
        {"id": from_account},
    ).first()
    if sender is None:
        raise AccountNotFound(f"Account {from_account} does not exist")
    receiver = conn.execute(
        text("select id from accounts where id = :id"), {"id": to_account}
    ).first()
    if receiver is None:
        raise AccountNotFound(f"Account {to_account} does not exist")

    # 3. Have we seen this idempotency key before?
    existing = _find_transfer(conn, idempotency_key)
    if existing is not None:
        same_request = (
            existing["from_account"] == from_account
            and existing["to_account"] == to_account
            and existing["amount_cents"] == amount_cents
        )
        if not same_request:
            raise IdempotencyKeyAlreadyUsed(
                "This key was already used for a different transfer"
            )
        return {**existing, "replayed": True}  # same request: return the original

    # 4. Does the sender have enough money?
    if not sender.allownegative and get_balance(conn, from_account) < amount_cents:
        raise InsufficientFunds("Not enough money in the sender's account")

    # 5. Write the transfer and both entries
    transfer_id = conn.execute(
        text("insert into transfers (idempotency_key) values (:key) returning id"),
        {"key": idempotency_key},
    ).scalar()
    for account, amount in ((from_account, -amount_cents), (to_account, amount_cents)):
        conn.execute(
            text(
                "insert into ledger_entries (transfer_id, account_id, amount_cents) "
                "values (:t, :a, :amt)"
            ),
            {"t": transfer_id, "a": account, "amt": amount},
        )

    return {
        "transfer_id": transfer_id,
        "from_account": from_account,
        "to_account": to_account,
        "amount_cents": amount_cents,
        "replayed": False,
    }