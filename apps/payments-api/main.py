import os
import uuid
from decimal import Decimal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="payments-api")
LEDGER_URL = os.getenv("LEDGER_URL", "http://ledger-service:8000")


class PaymentRequest(BaseModel):
    customer_id: str = Field(min_length=1)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(min_length=3, max_length=3)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/payments", status_code=201)
def create_payment(req: PaymentRequest):
    payment_id = str(uuid.uuid4())
    try:
        r = httpx.post(
            f"{LEDGER_URL}/entries",
            json={
                "payment_id": payment_id,
                "customer_id": req.customer_id,
                "amount": str(req.amount),
                "currency": req.currency.upper(),
            },
            timeout=5,
        )
        r.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="ledger unavailable")
    return {"payment_id": payment_id, "status": "SETTLED"}


@app.get("/payments/{payment_id}")
def get_payment(payment_id: str):
    try:
        r = httpx.get(f"{LEDGER_URL}/entries/{payment_id}", timeout=5)
        if r.status_code == 404:
            raise HTTPException(status_code=404, detail="payment not found")
        r.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="ledger unavailable")
    return r.json()
