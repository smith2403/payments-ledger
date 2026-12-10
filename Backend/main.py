from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from database import engine
from ledger import (
    AccountNotFound,
    IdempotencyKeyAlreadyUsed,
    InsufficientFunds,
    create_account,
    get_balance,
    record_transfer,
)

app = FastAPI()

class NewAccount(BaseModel):
    name: str
    allownegative: bool = False

class NewTransfer(BaseModel):
    from_account: int
    to_account: int
    amount_cents: int

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/accounts")
def post_account(body: NewAccount):
    with engine.begin() as conn:
        account_id = create_account(conn, body.name, allownegative=body.allownegative)
    return {"id": account_id, "name": body.name}

@app.get("/accounts/{account_id}/balance")
def read_balance(account_id: int):
    with engine.connect() as conn:
        return {"account_id": account_id, "balance_cents": get_balance(conn, account_id)}

@app.post("/transfers")
def post_transfer(body: NewTransfer, idempotency_key: str = Header()):
    try:
        with engine.begin() as conn:
            return record_transfer(
                conn,
                body.from_account,
                body.to_account,
                body.amount_cents,
                idempotency_key,
            )
    except AccountNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except IdempotencyKeyAlreadyUsed as e:
        raise HTTPException(status_code=409, detail=str(e))
    except (InsufficientFunds, ValueError) as e:
        raise HTTPException(status_code=422, detail=str(e))