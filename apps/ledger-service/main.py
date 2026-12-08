import os
from contextlib import asynccontextmanager, contextmanager
from decimal import Decimal

import psycopg2
from psycopg2.errors import UniqueViolation
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


@contextmanager
def db():
    conn = psycopg2.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )
    try:
        with conn, conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    with db() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ledger_entries (
                payment_id  TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                amount      NUMERIC(14,2) NOT NULL,
                currency    CHAR(3) NOT NULL,
                status      TEXT NOT NULL,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
    yield


app = FastAPI(title="ledger-service", lifespan=lifespan)


class Entry(BaseModel):
    payment_id: str
    customer_id: str
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(min_length=3, max_length=3)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/entries", status_code=201)
def create_entry(e: Entry):
    try:
        with db() as cur:
            cur.execute(
                "INSERT INTO ledger_entries (payment_id, customer_id, amount, currency, status) "
                "VALUES (%s, %s, %s, %s, 'SETTLED')",
                (e.payment_id, e.customer_id, e.amount, e.currency),
            )
    except UniqueViolation:
        raise HTTPException(status_code=409, detail="duplicate payment_id")
    return {"payment_id": e.payment_id, "status": "SETTLED"}


@app.get("/entries/{payment_id}")
def get_entry(payment_id: str):
    with db() as cur:
        cur.execute(
            "SELECT payment_id, customer_id, amount, currency, status, created_at "
            "FROM ledger_entries WHERE payment_id = %s",
            (payment_id,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="not found")
    return {
        "payment_id": row[0],
        "customer_id": row[1],
        "amount": str(row[2]),
        "currency": row[3],
        "status": row[4],
        "created_at": row[5].isoformat(),
    }
