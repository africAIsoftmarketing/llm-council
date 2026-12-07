"""Chariow payments (v46) — second provider next to PayPal, same credit packs.

Flow
----
1. POST /api/payments/chariow/checkout  (signed-in user, pack_id + name/phone)
   -> a ChariowCheckout row (ref) is stored, then Chariow `POST /v1/checkout`
      is called with the pack's licence product, the user's e-mail, a
      redirect_url back to /credits?chariow_ref=<ref> and custom_metadata
      {user_id, pack_id, checkout_ref}. The browser goes to checkout_url.
2. Chariow sends a Pulse (webhook) `successful.sale` to
   POST /api/payments/chariow/pulse, signed with HMAC-SHA256 of the raw body
   (header x-chariow-signature: "sha256=<hex>", secret whsec_... per Pulse).
   -> the sale is matched to its checkout and the pack's credits are added.
3. When the customer comes back, the page polls
   GET /api/payments/chariow/checkouts/{ref}; if the Pulse has not arrived yet
   the server asks Chariow (`GET /v1/sales/{id}`) and credits a completed sale.

Credits are server-authoritative: the amount paid must equal the price set in
the `chariow` setting and the product must be the pack's product. A sale can
only be credited once (unique credit_transactions.chariow_sale_id + row lock).

Env vars: CHARIOW_API_KEY (sk_..., scopes checkout.write + sales.read),
CHARIOW_PULSE_SECRET (whsec_...), APP_BASE_URL (public URL of the app, used for
the redirect), optional CHARIOW_API_BASE (default https://api.chariow.com/v1).
"""

import os
import re
import hmac
import uuid
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, desc, func
from sqlalchemy.exc import IntegrityError

try:
    from .db import SessionLocal, User, ChariowCheckout, credit_user
    from .auth import get_current_user, get_current_admin
    from . import settings_store
except ImportError:
    from db import SessionLocal, User, ChariowCheckout, credit_user
    from auth import get_current_user, get_current_admin
    import settings_store

log = logging.getLogger("chariow")

router = APIRouter(prefix="/api/payments/chariow", tags=["payments-chariow"])

PAID_SALE_STATUSES = {"completed", "settled"}
FAILED_SALE_STATUSES = {"failed": "failed", "abandoned": "abandoned"}
MAX_PENDING_PER_HOUR = 10
AMOUNT_TOLERANCE = 0.5  # currency units (XOF has no decimals)


# ===================== Configuration =====================

def _api_key() -> str:
    return os.environ.get("CHARIOW_API_KEY", "").strip()


def _pulse_secret() -> str:
    return os.environ.get("CHARIOW_PULSE_SECRET", "").strip()


def _api_base() -> str:
    return os.environ.get("CHARIOW_API_BASE", "https://api.chariow.com/v1").rstrip("/")


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def get_chariow_config() -> Dict[str, Any]:
    """Normalized `chariow` setting plus `available` (enabled AND API key set)."""
    cfg = settings_store.normalize_chariow(await settings_store.get_setting("chariow", {}))
    cfg["available"] = bool(cfg["enabled"] and _api_key())
    return cfg


async def public_config() -> Dict[str, Any]:
    """What the browser may know (no product ids, no secrets)."""
    cfg = await get_chariow_config()
    return {
        "enabled": cfg["available"],
        "currency": cfg["currency"],
        "default_country_code": cfg["default_country_code"],
    }


def pack_price(cfg: Dict[str, Any], pack_id: str) -> Optional[Dict[str, Any]]:
    """The Chariow product/price for a pack, or None if the pack is PayPal-only."""
    if not cfg.get("available"):
        return None
    return cfg["products"].get(pack_id)


async def _find_pack(pack_id: str) -> Optional[Dict[str, Any]]:
    packs = await settings_store.get_setting("credit_packs", [])
    for p in packs:
        if p.get("id") == pack_id:
            return p
    return None


# ===================== Chariow HTTP client =====================

async def _chariow(method: str, path: str, json: Optional[dict] = None) -> Tuple[int, Any]:
    key = _api_key()
    if not key:
        raise HTTPException(status_code=503, detail="chariow_not_configured")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.request(
                method, f"{_api_base()}{path}", json=json,
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            )
    except httpx.HTTPError as exc:
        log.warning("Chariow %s %s failed: %s", method, path, exc)
        raise HTTPException(status_code=502, detail="chariow_unreachable")
    try:
        body = r.json()
    except ValueError:
        body = {"message": r.text[:500]}
    return r.status_code, body


def _error_message(body: Any) -> str:
    """Human-readable message from a Chariow error body ({message, errors:{field:[..]}})."""
    if not isinstance(body, dict):
        return "Erreur Chariow"
    errors = body.get("errors")
    if isinstance(errors, dict) and errors:
        parts = []
        for field, msgs in errors.items():
            msg = msgs[0] if isinstance(msgs, list) and msgs else msgs
            parts.append(f"{field}: {msg}")
        return "; ".join(parts)[:500]
    return str(body.get("message") or "Erreur Chariow")[:500]


# ===================== Amount helpers =====================

def _amount_value(amount: Any) -> Optional[float]:
    """Chariow amounts are objects {value, formatted, short, currency}."""
    if isinstance(amount, dict):
        amount = amount.get("value")
    if amount is None:
        return None
    if isinstance(amount, (int, float)):
        return float(amount)
    text = re.sub(r"[^\d.,-]", "", str(amount)).replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _amount_currency(amount: Any) -> Optional[str]:
    if isinstance(amount, dict) and amount.get("currency"):
        cur = amount["currency"]
        if isinstance(cur, dict):
            cur = cur.get("code") or cur.get("value")
        return str(cur).upper() if cur else None
    return None


def amount_matches(amount: Any, expected: float, currency: str) -> bool:
    value = _amount_value(amount)
    if value is None:
        return False
    cur = _amount_currency(amount)
    if cur and cur != currency.upper():
        return False
    return abs(value - float(expected)) <= AMOUNT_TOLERANCE


# ===================== Settlement (shared by Pulse and return page) =====================

async def settle_sale(
    *,
    sale_id: str,
    sale_status: Optional[str],
    amount: Any,
    product_id: Optional[str],
    checkout_ref: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    customer_email: Optional[str] = None,
    origin: str = "pulse",
) -> Dict[str, Any]:
    """Credit a paid Chariow sale exactly once. Returns {status, granted, credits?}.

    The checkout is found by sale id, then by our ref (custom_metadata or the
    return page), then — for a purchase made directly on the Chariow store —
    by the buyer's e-mail matched to an existing account.
    """
    metadata = metadata if isinstance(metadata, dict) else {}
    cfg = await get_chariow_config()
    status_l = (sale_status or "").lower()

    async with SessionLocal() as session:
        row: Optional[ChariowCheckout] = await session.scalar(
            select(ChariowCheckout).where(ChariowCheckout.sale_id == sale_id).with_for_update()
        )
        ref = checkout_ref or metadata.get("checkout_ref")
        if row is None and ref:
            try:
                row = await session.scalar(
                    select(ChariowCheckout).where(ChariowCheckout.ref == uuid.UUID(str(ref))).with_for_update()
                )
            except ValueError:
                row = None
            if row is not None and row.sale_id and row.sale_id != sale_id:
                log.warning("Chariow sale %s claims checkout %s already bound to %s", sale_id, ref, row.sale_id)
                return {"status": "ignored", "reason": "ref_bound_to_other_sale", "granted": 0}
            if row is not None and not row.sale_id:
                row.sale_id = sale_id

        if row is None:
            # Sale not started from the app: bought on the Chariow store page.
            pack_id = next((pid for pid, p in cfg["products"].items() if p["product_id"] == product_id), None)
            user = None
            uid = metadata.get("user_id")
            if uid:
                try:
                    user = await session.get(User, uuid.UUID(str(uid)))
                except ValueError:
                    user = None
            if user is None and customer_email:
                user = await session.scalar(select(User).where(func.lower(User.email) == customer_email.strip().lower()))
            pack = await _find_pack(pack_id) if pack_id else None
            if not (pack_id and pack and user):
                log.info("Chariow sale %s: no matching pack/account (product=%s, email=%s)",
                         sale_id, product_id, customer_email)
                return {"status": "ignored", "reason": "no_matching_account_or_pack", "granted": 0}
            row = ChariowCheckout(
                ref=uuid.uuid4(), user_id=user.id, pack_id=pack_id, product_id=product_id,
                sale_id=sale_id, credits=int(pack.get("credits", 0) or 0),
                expected_amount=str(cfg["products"][pack_id]["price"]), currency=cfg["currency"],
                status="awaiting_payment", source="store",
            )
            session.add(row)
            await session.flush()

        if row.status == "credited":
            user = await session.get(User, row.user_id)
            await session.commit()
            return {"status": "credited", "granted": 0, "already": True, "credits": user.credits if user else None}

        if status_l in FAILED_SALE_STATUSES:
            row.status = FAILED_SALE_STATUSES[status_l]
            row.updated_at = _now()
            await session.commit()
            return {"status": row.status, "granted": 0}

        if status_l not in PAID_SALE_STATUSES:
            row.status = "awaiting_payment"
            row.updated_at = _now()
            await session.commit()
            return {"status": "awaiting_payment", "granted": 0}

        if product_id and product_id != row.product_id:
            row.status, row.detail, row.updated_at = "error", f"product {product_id} != {row.product_id}", _now()
            await session.commit()
            log.warning("Chariow sale %s: product mismatch (%s != %s)", sale_id, product_id, row.product_id)
            return {"status": "error", "reason": "product_mismatch", "granted": 0}

        if not amount_matches(amount, float(row.expected_amount), row.currency):
            row.status = "amount_mismatch"
            row.detail = f"paid {_amount_value(amount)} {_amount_currency(amount) or ''} expected {row.expected_amount} {row.currency}"
            row.updated_at = _now()
            await session.commit()
            log.warning("Chariow sale %s: %s", sale_id, row.detail)
            return {"status": "amount_mismatch", "granted": 0}

        pack = await _find_pack(row.pack_id)
        pack_name = (pack or {}).get("name", row.pack_id)
        new_balance = await credit_user(
            session, row.user_id, int(row.credits), "purchase",
            chariow_sale_id=sale_id, reason=f"Achat pack {pack_name} (Chariow)",
        )
        row.updated_at = _now()
        if new_balance is None:  # already credited by another path
            row.status = "credited"
            user = await session.get(User, row.user_id)
            await session.commit()
            return {"status": "credited", "granted": 0, "already": True, "credits": user.credits if user else None}
        row.status, row.credited_at, row.detail = "credited", _now(), f"credited via {origin}"
        try:
            await session.commit()
        except IntegrityError:
            # Concurrent settlement of the same sale won the unique index.
            await session.rollback()
            return {"status": "credited", "granted": 0, "already": True}
    log.info("Chariow sale %s credited (%s credits, via %s)", sale_id, row.credits, origin)
    return {"status": "credited", "granted": int(row.credits), "credits": new_balance}


# ===================== User endpoints =====================

_PHONE_DIGITS = re.compile(r"\D+")


@router.post("/checkout")
async def start_checkout(body: dict, request: Request, user: User = Depends(get_current_user)):
    cfg = await get_chariow_config()
    if not cfg["available"]:
        raise HTTPException(status_code=503, detail="chariow_not_configured")
    pack_id = str(body.get("pack_id") or "")
    pack = await _find_pack(pack_id)
    product = cfg["products"].get(pack_id)
    if not pack or not product:
        raise HTTPException(status_code=404, detail="pack_not_found")

    first_name = str(body.get("first_name") or "").strip()[:50]
    last_name = str(body.get("last_name") or "").strip()[:50]
    phone_number = _PHONE_DIGITS.sub("", str(body.get("phone_number") or ""))
    country_code = str(body.get("phone_country_code") or cfg["default_country_code"]).strip().upper()
    if not first_name or not last_name:
        raise HTTPException(status_code=400, detail="name_required")
    if len(phone_number) < 6 or len(phone_number) > 15:
        raise HTTPException(status_code=400, detail="phone_invalid")
    if not re.fullmatch(r"[A-Z]{2}", country_code):
        raise HTTPException(status_code=400, detail="country_invalid")

    async with SessionLocal() as session:
        recent = await session.scalar(
            select(func.count()).select_from(ChariowCheckout).where(
                ChariowCheckout.user_id == user.id,
                ChariowCheckout.status.in_(("initiated", "awaiting_payment")),
                ChariowCheckout.created_at >= _now() - timedelta(hours=1),
            )
        )
        if (recent or 0) >= MAX_PENDING_PER_HOUR:
            raise HTTPException(status_code=429, detail="too_many_pending_checkouts")
        row = ChariowCheckout(
            ref=uuid.uuid4(), user_id=user.id, pack_id=pack_id, product_id=product["product_id"],
            credits=int(pack.get("credits", 0) or 0), expected_amount=str(product["price"]),
            currency=cfg["currency"], status="initiated", source="app",
        )
        session.add(row)
        await session.commit()
        ref = str(row.ref)

    base = os.environ.get("APP_BASE_URL", "").strip().rstrip("/") or str(request.base_url).rstrip("/")
    payload: Dict[str, Any] = {
        "product_id": product["product_id"],
        "email": user.email,
        "first_name": first_name,
        "last_name": last_name,
        "phone": {"number": phone_number, "country_code": country_code},
        "redirect_url": f"{base}/credits?chariow_ref={ref}",
        "custom_metadata": {"user_id": str(user.id), "pack_id": pack_id, "checkout_ref": ref},
    }
    client_ip = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (
        request.client.host if request.client else "")
    if client_ip and client_ip not in ("127.0.0.1", "::1", "testclient"):
        payload["customer_ip"] = client_ip

    status_code, data = await _chariow("POST", "/checkout", payload)

    async def _mark(status: str, detail: Optional[str] = None, sale_id: Optional[str] = None):
        async with SessionLocal() as session:
            r = await session.get(ChariowCheckout, uuid.UUID(ref))
            r.status, r.detail, r.updated_at = status, detail, _now()
            if sale_id:
                r.sale_id = sale_id
            await session.commit()

    if status_code not in (200, 201):
        msg = _error_message(data)
        await _mark("error", f"HTTP {status_code}: {msg}")
        log.warning("Chariow checkout failed (%s): %s", status_code, msg)
        if status_code in (400, 409, 422):
            raise HTTPException(status_code=400, detail=msg)
        raise HTTPException(status_code=502, detail="chariow_checkout_failed")

    d = (data or {}).get("data") or {}
    step = d.get("step")
    purchase = d.get("purchase") or {}
    sale_id = purchase.get("id")

    if step == "payment":
        checkout_url = (d.get("payment") or {}).get("checkout_url")
        if not checkout_url or not sale_id:
            await _mark("error", "missing checkout_url or sale id")
            raise HTTPException(status_code=502, detail="chariow_checkout_failed")
        await _mark("awaiting_payment", sale_id=sale_id)
        return {"ref": ref, "checkout_url": checkout_url, "sale_id": sale_id}

    if step == "completed" and sale_id:
        await _mark("awaiting_payment", sale_id=sale_id)
        result = await settle_sale(
            sale_id=sale_id, sale_status=purchase.get("status") or "completed",
            amount=purchase.get("amount"), product_id=(purchase.get("product") or {}).get("id"),
            checkout_ref=ref, origin="checkout",
        )
        return {"ref": ref, "checkout_url": None, "sale_id": sale_id, **result}

    msg = d.get("message") or "Achat refusé par Chariow"
    await _mark("error", f"step={step}: {msg}")
    raise HTTPException(status_code=400, detail=str(msg)[:300])


@router.get("/checkouts/{ref}")
async def checkout_status(ref: str, user: User = Depends(get_current_user)):
    """Status for the return page; reconciles with Chariow if still pending."""
    try:
        ref_uuid = uuid.UUID(ref)
    except ValueError:
        raise HTTPException(status_code=404, detail="checkout_not_found")
    async with SessionLocal() as session:
        row = await session.get(ChariowCheckout, ref_uuid)
        if not row or row.user_id != user.id:
            raise HTTPException(status_code=404, detail="checkout_not_found")
        snapshot = row.public_dict()

    result: Dict[str, Any] = {"status": snapshot["status"], "granted": 0}
    if snapshot["status"] in ("initiated", "awaiting_payment") and snapshot["sale_id"] and _api_key():
        code, data = await _chariow("GET", f"/sales/{snapshot['sale_id']}")
        if code == 200:
            sale = (data or {}).get("data") or {}
            result = await settle_sale(
                sale_id=snapshot["sale_id"], sale_status=sale.get("status"),
                amount=sale.get("amount"), product_id=(sale.get("product") or {}).get("id"),
                checkout_ref=ref, customer_email=(sale.get("customer") or {}).get("email"),
                origin="return",
            )
        else:
            log.info("Chariow GET sale %s -> %s", snapshot["sale_id"], code)

    async with SessionLocal() as session:
        fresh = await session.get(User, user.id)
        row = await session.get(ChariowCheckout, ref_uuid)
    return {
        "ref": ref, "status": row.status, "pack_id": row.pack_id, "credits_granted": row.credits
        if row.status == "credited" else 0, "granted_now": int(result.get("granted") or 0),
        "credits": fresh.credits,
    }


# ===================== Pulse (webhook) =====================

def verify_signature(raw_body: bytes, header_value: str, secret: str) -> bool:
    """x-chariow-signature = "sha256=" + hex(HMAC-SHA256(secret, raw body))."""
    if not (header_value and secret):
        return False
    received = header_value.strip()
    if received.lower().startswith("sha256="):
        received = received[7:]
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    if len(received) != len(expected):
        return False
    return hmac.compare_digest(expected, received.lower())


def _event_name(request: Request, payload: Dict[str, Any]) -> str:
    name = request.headers.get("x-pulse-event") or ""
    if not name:
        ev = payload.get("event")
        if isinstance(ev, dict):
            ev = ev.get("name") or ev.get("type") or ev.get("value")
        name = ev or ""
    return str(name).strip().lower()


@router.post("/pulse")
async def chariow_pulse(request: Request):
    secret = _pulse_secret()
    if not secret:
        # Never credit from an unsigned call.
        raise HTTPException(status_code=503, detail="pulse_secret_not_configured")
    raw = await request.body()
    if not verify_signature(raw, request.headers.get("x-chariow-signature", ""), secret):
        raise HTTPException(status_code=401, detail="invalid_signature")
    try:
        import json as _json
        payload = _json.loads(raw.decode("utf-8") or "{}")
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid_json")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid_json")

    event = _event_name(request, payload)
    delivery = request.headers.get("x-pulse-delivery-id", "")
    sale = payload.get("sale") if isinstance(payload.get("sale"), dict) else {}
    sale_id = str(sale.get("id") or "")
    product = payload.get("product") if isinstance(payload.get("product"), dict) else {}
    customer = payload.get("customer") if isinstance(payload.get("customer"), dict) else {}
    metadata = sale.get("custom_metadata")
    if not isinstance(metadata, dict):
        checkout = payload.get("checkout") if isinstance(payload.get("checkout"), dict) else {}
        metadata = checkout.get("custom_metadata") if isinstance(checkout.get("custom_metadata"), dict) else {}

    # Always answer 2xx to a valid signed delivery we do not act on: after 5
    # failed deliveries Chariow disables the Pulse.
    if not sale_id or sale_id.startswith("test_"):
        log.info("Chariow Pulse %s (%s) acknowledged without action (test or no sale)", event, delivery)
        return {"ok": True, "action": "none", "event": event}

    if event == "successful.sale":
        status = sale.get("status") or "completed"
        if str(status).lower() not in PAID_SALE_STATUSES:
            status = "completed"  # the event itself means the sale succeeded
    elif event == "failed.sale":
        status = "failed"
    elif event == "abandoned.sale":
        status = "abandoned"
    else:
        return {"ok": True, "action": "none", "event": event}

    try:
        result = await settle_sale(
            sale_id=sale_id, sale_status=status, amount=sale.get("amount"),
            product_id=product.get("id"), metadata=metadata,
            customer_email=customer.get("email"), origin=f"pulse:{delivery or 'n/a'}",
        )
    except Exception:  # noqa: BLE001 — let Chariow retry on unexpected errors
        log.exception("Chariow Pulse %s for sale %s failed", event, sale_id)
        raise HTTPException(status_code=500, detail="processing_failed")
    return {"ok": True, "event": event, **{k: v for k, v in result.items() if k != "credits"}}


# ===================== Admin =====================

@router.get("/admin/checkouts")
async def admin_list_checkouts(admin: User = Depends(get_current_admin)):
    async with SessionLocal() as session:
        rows = (await session.scalars(
            select(ChariowCheckout).order_by(desc(ChariowCheckout.created_at)).limit(100)
        )).all()
        emails = {}
        ids = {r.user_id for r in rows}
        if ids:
            for u in (await session.scalars(select(User).where(User.id.in_(ids)))).all():
                emails[u.id] = u.email
    out = []
    for r in rows:
        d = r.public_dict()
        d["email"] = emails.get(r.user_id)
        out.append(d)
    return {
        "checkouts": out,
        "env": {"api_key": bool(_api_key()), "pulse_secret": bool(_pulse_secret()),
                "app_base_url": os.environ.get("APP_BASE_URL", "")},
    }


@router.post("/admin/checkouts/{ref}/reconcile")
async def admin_reconcile(ref: str, admin: User = Depends(get_current_admin)):
    """Ask Chariow for the sale's status and credit it if paid (idempotent)."""
    try:
        ref_uuid = uuid.UUID(ref)
    except ValueError:
        raise HTTPException(status_code=404, detail="checkout_not_found")
    async with SessionLocal() as session:
        row = await session.get(ChariowCheckout, ref_uuid)
        if not row:
            raise HTTPException(status_code=404, detail="checkout_not_found")
        sale_id = row.sale_id
    if not sale_id:
        raise HTTPException(status_code=400, detail="no_sale_id")
    code, data = await _chariow("GET", f"/sales/{sale_id}")
    if code != 200:
        raise HTTPException(status_code=502, detail=f"chariow_get_sale_{code}")
    sale = (data or {}).get("data") or {}
    return await settle_sale(
        sale_id=sale_id, sale_status=sale.get("status"), amount=sale.get("amount"),
        product_id=(sale.get("product") or {}).get("id"), checkout_ref=ref,
        customer_email=(sale.get("customer") or {}).get("email"), origin="admin",
    )
