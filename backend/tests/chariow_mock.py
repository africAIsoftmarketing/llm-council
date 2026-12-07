"""Minimal stand-in for the Chariow Public API, for local tests only.

Run:  uvicorn backend.tests.chariow_mock:app --port 8199
Point the app at it with CHARIOW_API_BASE=http://localhost:8199/v1.
Responses follow the documented shapes (data.step / data.purchase / data.payment).
Control endpoints: POST /_set/{sale_id} {"status": "...", "amount": 2500}, GET /_last.
"""
import uuid
from fastapi import FastAPI, Header, HTTPException

app = FastAPI()
SALES = {}
LAST = {}
PRICES = {"prd_xy92zzl6": 2500, "prd_xcw3il04": 7500, "prd_qmkm3bwl": 20000}


def _amount(v):
    return {"value": v, "formatted": f"{v} F CFA", "short": f"{v}", "currency": "XOF"}


@app.post("/v1/checkout")
async def checkout(body: dict, authorization: str = Header("")):
    if not authorization.startswith("Bearer sk_"):
        raise HTTPException(401, "bad key")
    LAST.clear(); LAST.update(body)
    pid = body.get("product_id")
    if pid not in PRICES:
        raise HTTPException(404, "product not found")
    if body.get("phone", {}).get("number") == "000000":
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=422, content={"message": "invalid", "data": [],
                            "errors": {"phone.number": ["Le numéro de téléphone est invalide."]}})
    sid = "sal_" + uuid.uuid4().hex[:10]
    SALES[sid] = {"id": sid, "status": "awaiting_payment", "amount": _amount(PRICES[pid]),
                  "product": {"id": pid}, "customer": {"email": body.get("email")},
                  "custom_metadata": body.get("custom_metadata")}
    return {"data": {"step": "payment", "message": None,
                     "purchase": {"id": sid, "status": "awaiting_payment", "amount": _amount(PRICES[pid]),
                                  "product": {"id": pid}},
                     "payment": {"checkout_url": f"https://pay.example/{sid}", "transaction_id": "t1",
                                 "gateway": "mock"}}}


@app.get("/v1/sales/{sid}")
async def get_sale(sid: str):
    if sid not in SALES:
        raise HTTPException(404)
    return {"data": SALES[sid]}


@app.post("/_set/{sid}")
async def set_sale(sid: str, body: dict):
    SALES[sid]["status"] = body.get("status", SALES[sid]["status"])
    if "amount" in body:
        SALES[sid]["amount"] = _amount(body["amount"])
    return SALES[sid]


@app.get("/_last")
async def last():
    return LAST
