# Project Notes: Payments Ledger

My own notes, in plain English, on what I'm building and what I've learned. Updated as I go.

---

## 1. What I'm building

A small payments engine, like the hidden machinery inside an app such as PayPal or Revolut.

It does three main things:
1. **Moves money between accounts** and keeps a perfect record of every movement.
2. **Never charges twice.** If the same request arrives again (for example, the internet dropped and the app retried), the money moves only once.
3. **Flags suspicious transfers** for a human to review. The fraud check only flags. It never changes the money records.

Later it will also have a dashboard (React) and a nightly job that compares my records against a fake bank file to find mismatches (reconciliation).

**Why this project:** it shows I can build software where mistakes matter, and it fits junior software engineer and backend roles.

---

## 2. The tools I'm using

| Tool | What it's for |
|---|---|
| Python + FastAPI | The backend, which receives requests like "move 50 euros" |
| PostgreSQL (in Docker) | The database that stores accounts and ledger entries |
| SQLAlchemy | Lets Python talk to the database |
| pytest | Tests that prove my rules work |
| React | The dashboard (later) |
| Git + GitHub | Saves my work and shows it to others |

My workflow for each piece is **Research, Plan, Implement**: first understand it, then write a plan, then build one small step at a time and commit.

---

## 3. What I've done so far

### Setup (Friday 4 December)
- Installed Python, Docker Desktop, Node.js and VS Code.
- Created the GitHub repo `payments-ledger`, with a `backend` folder.
- Started PostgreSQL in Docker using a `docker-compose.yml` file. Checked it with `docker ps`, which showed the container running on port 5432.
- Created a FastAPI app with one `/health` endpoint that replies `{"status": "ok"}`.

### Problems I hit and how I fixed them
- **"Internal Server Error" from FastAPI.** The error came from inside FastAPI, not my code. The newest `opentelemetry` packages didn't match this FastAPI version. Fix: install version 1.45.1 of `opentelemetry-api` and `opentelemetry-sdk`.
- **`git commit` failed.** I forgot `-m` before the message. Correct form: `git commit -m "message"`.
- **`git push` was rejected.** GitHub had a README my laptop didn't have. Fix: `git pull origin main --allow-unrelated-histories --no-edit`, then push again.
- **pgAdmin and port 5432.** A Postgres installed on Windows uses the same port as my Docker one. I connected pgAdmin to the Docker database (user `ledger`, password `ledger`, database `ledger`) and checked it with a small Python script.
- pytest found no tests because my file was named testDatabase.py. Test files must be named test_*.py."

### Learning (Research)
**How a ledger works:**
- A ledger is a list of money movements. I never just change a balance number. I add new lines.
- Every transfer creates **two entries**: money leaving one account and money arriving in another. The two amounts add up to **zero**.
- A balance is the total of all an account's entries.
- Entries are **never edited or deleted**. A mistake is fixed by adding a reversing entry, so the history stays trustworthy (this is the audit trail).

**Why store money in cents:** computers make tiny errors with decimals (0.1 + 0.2 is not exactly 0.3). Storing 50.00 euros as `5000` cents avoids this.

**What idempotency means:** if the same request arrives twice with the same key, the database refuses to create a second transfer, and the API returns the original result. Nothing is processed again and nothing is updated.

**How SQLAlchemy handles transactions** (from the official docs):
- The engine is created once and reused.
- `with engine.begin() as connection:` is "begin once". It commits at the end, and **rolls back automatically if an error happens**.
- I'll use this for every write, so a transfer either saves both entries or neither.

### The database tables
Three tables, created in PostgreSQL through pgAdmin:

1. **accounts**: id, name, currency, created_at.
2. **transfers**: id, `idempotency_key` (must be unique), status, created_at.
3. **ledger_entries**: id, transfer_id, account_id, `amount_cents` (negative = out, positive = in), created_at.

**Rules the database enforces itself:**
- The idempotency key must be unique.
- An entry must point to a real account and a real transfer (foreign keys).
- An entry's amount can't be zero.

"A transfer's entries must sum to zero" can't be a simple table rule, so I'll enforce it in the transfer function and test it.

### Tests
Wrote `test_schema.py` with four tests:
1. A normal transfer has two entries that add up to zero.
2. A duplicate idempotency key is rejected.
3. A zero-amount entry is rejected.
4. An entry for an account that doesn't exist is rejected.

Each test runs inside a transaction that is rolled back at the end, so it leaves nothing behind in the database.

---

## 4. Status

- [x] Setup and tools
- [x] Database running in Docker
- [x] Backend health endpoint
- [x] Three tables created
- [x] Python connects to the database
- [x] Schema tests written 
- [ ] `record_transfer()` function, writing both entries in one transaction
- [ ] Transfers API with idempotency
- [ ] Reconciliation job
- [ ] Fraud flags
- [ ] React dashboard
- [ ] README, live deployment

## 5. Next steps

**Thursday:** build `record_transfer()`. It must check the sender has enough balance, write the transfer and both entries together in one transaction, and return the original result if the same idempotency key is used again. Then test it, including many requests at once.

---

## 6. Commands I keep needing

| What | Command |
|---|---|
| Start Docker database | `docker compose up -d` |
| Check it's running | `docker ps` |
| Activate Python environment | `.venv\Scripts\activate` (in `backend`) |
| Run the backend | `uvicorn main:app --reload` |
| Run tests | `pytest -v` |
| Save work to GitHub | `git add .` then `git commit -m "message"` then `git push` |