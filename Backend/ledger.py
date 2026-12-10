from sqlalchemy import text


def create_account(connection, name, currency="EUR"):
    """Create an account and return its id."""
    return connection.execute(
        text(
            "insert into accounts (name, currency) "
            "values (:name, :currency) returning id"
        ),
        {"name": name, "currency": currency},
    ).scalar()


def get_balance(connection, account_id):
    """Balance in cents = the total of all the account's entries."""
    return connection.execute(
        text(
            "select cast(coalesce(sum(amount_cents), 0) as bigint) "
            "from ledger_entries where account_id = :id"
        ),
        {"id": account_id},
    ).scalar()