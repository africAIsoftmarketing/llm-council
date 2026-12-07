"""app_settings accessor with a 60s in-memory cache and default seeding.

Settings live in Postgres (table app_settings, JSONB value). config_manager
reads council_models / chairman_model from here so the admin can change them at
runtime with no redeploy.
"""

import time
import asyncio
from typing import Any, Dict, Optional

from sqlalchemy import select

try:
    from .db import SessionLocal, AppSetting
    from . import config as base_config
except ImportError:
    from db import SessionLocal, AppSetting
    import config as base_config

_CACHE: Dict[str, Any] = {}
_CACHE_TS: Dict[str, float] = {}
_TTL = 60.0

DEFAULT_SETTINGS: Dict[str, Any] = {
    "council_models": base_config.COUNCIL_MODELS,
    "chairman_model": base_config.CHAIRMAN_MODEL,
    "credit_packs": [
        {"id": "decouverte", "name": "Découverte", "price_cad": 5, "credits": 50},
        {"id": "standard", "name": "Standard", "price_cad": 15, "credits": 200},
        {"id": "pro", "name": "Pro", "price_cad": 40, "credits": 650},
    ],
    "request_cost": {"standard": 10, "vision": 15},
    "credits_per_usd": 500.0,
    "minimum_credits_per_request": 2,
    # Free discovery pack (admin, Tarification tab). While enabled, a user can
    # take the chosen pack for free (no PayPal) until they have received
    # `max_credits` free credits in total; PayPal is then required again.
    "free_discovery": {"enabled": False, "pack_id": "decouverte", "max_credits": 40},
    # v46 Chariow (Administration → Tarification). Second payment provider next
    # to PayPal: each credit pack maps to a published Chariow licence product.
    # Prices are in `currency` (XOF = F CFA) and must equal the Chariow price.
    # The API key and the Pulse signing secret are env vars, never settings.
    "chariow": {
        "enabled": True,
        "currency": "XOF",
        "default_country_code": "BF",
        "products": {
            "decouverte": {"product_id": "prd_xy92zzl6", "price": 2500},
            "standard": {"product_id": "prd_xcw3il04", "price": 7500},
            "pro": {"product_id": "prd_qmkm3bwl", "price": 20000},
        },
    },
    # PromptParfait / PromptPerfect (Administration → PromptParfait). Rewrites the
    # user's request for the council with a free OpenRouter model. Themes: None
    # means the catalogue in promptperfect_themes.py.
    "prompt_perfect": {
        "enabled": True,
        "model": "openrouter/free",
        "fallback_models": [],
        "rate_limit_per_hour": 10,
        "max_input_chars": 6000,
        "timeout_seconds": 60,
        "deny_data_collection": False,
        "themes_override": None,
    },
}


def normalize_free_discovery(raw: Any) -> Dict[str, Any]:
    """Coerce the `free_discovery` setting into {enabled, pack_id, max_credits}."""
    raw = raw if isinstance(raw, dict) else {}
    try:
        max_credits = max(0, int(raw.get("max_credits", 0) or 0))
    except (TypeError, ValueError):
        max_credits = 0
    return {
        "enabled": bool(raw.get("enabled", False)),
        "pack_id": str(raw.get("pack_id") or "decouverte"),
        "max_credits": max_credits,
    }


def normalize_chariow(raw: Any) -> Dict[str, Any]:
    """Coerce the `chariow` setting into {enabled, currency, default_country_code, products}.

    products = {pack_id: {product_id, price}}; entries without a product id or
    with a non-positive price are dropped (that pack is then PayPal-only).
    """
    raw = raw if isinstance(raw, dict) else {}
    products: Dict[str, Dict[str, Any]] = {}
    for pack_id, item in (raw.get("products") or {}).items():
        if not isinstance(item, dict):
            continue
        product_id = str(item.get("product_id") or "").strip()
        try:
            price = float(item.get("price", 0) or 0)
        except (TypeError, ValueError):
            price = 0.0
        if not product_id or price <= 0:
            continue
        products[str(pack_id)] = {
            "product_id": product_id,
            "price": int(price) if float(price).is_integer() else round(price, 2),
        }
    currency = str(raw.get("currency") or "XOF").strip().upper()[:3] or "XOF"
    country = str(raw.get("default_country_code") or "BF").strip().upper()[:2] or "BF"
    return {
        "enabled": bool(raw.get("enabled", False)),
        "currency": currency,
        "default_country_code": country,
        "products": products,
    }


async def seed_defaults():
    """Insert any missing default settings (idempotent)."""
    async with SessionLocal() as session:
        existing = set((await session.scalars(select(AppSetting.key))).all())
        changed = False
        for key, value in DEFAULT_SETTINGS.items():
            if key not in existing:
                session.add(AppSetting(key=key, value=value))
                changed = True
        if changed:
            await session.commit()
    _CACHE.clear()
    _CACHE_TS.clear()


async def get_setting(key: str, default: Any = None) -> Any:
    now = time.time()
    if key in _CACHE and (now - _CACHE_TS.get(key, 0)) < _TTL:
        return _CACHE[key]
    async with SessionLocal() as session:
        row = await session.get(AppSetting, key)
        value = row.value if row else DEFAULT_SETTINGS.get(key, default)
    _CACHE[key] = value
    _CACHE_TS[key] = now
    return value


async def set_setting(key: str, value: Any, updated_by=None) -> Any:
    from datetime import datetime, timezone
    async with SessionLocal() as session:
        row = await session.get(AppSetting, key)
        if row:
            row.value = value
            row.updated_at = datetime.now(timezone.utc)
            row.updated_by = updated_by
        else:
            session.add(AppSetting(key=key, value=value, updated_by=updated_by))
        await session.commit()
    _CACHE[key] = value
    _CACHE_TS[key] = time.time()
    _SYNC_CACHE.pop(key, None)
    _SYNC_TS.pop(key, None)
    return value


async def get_all_settings() -> Dict[str, Any]:
    async with SessionLocal() as session:
        rows = (await session.scalars(select(AppSetting))).all()
    out = dict(DEFAULT_SETTINGS)
    for r in rows:
        out[r.key] = r.value
    return out


# ---- Synchronous helper for config_manager (called from sync/council code) ----
# Uses psycopg2 (loop-independent) so it is safe to call from inside the async
# request loop without touching the asyncpg engine (which is loop-bound).
_SYNC_CACHE: Dict[str, Any] = {}
_SYNC_TS: Dict[str, float] = {}


def get_setting_sync(key: str, default: Any = None) -> Any:
    now = time.time()
    if key in _SYNC_CACHE and (now - _SYNC_TS.get(key, 0)) < _TTL:
        return _SYNC_CACHE[key]
    import os
    value = DEFAULT_SETTINGS.get(key, default)
    dsn = os.environ.get("DATABASE_URL", "")
    if dsn:
        try:
            import psycopg2
            conn = psycopg2.connect(dsn, sslmode=os.environ.get("DB_SSLMODE", "require"))
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT value FROM app_settings WHERE key = %s", (key,))
                    row = cur.fetchone()
                    if row:
                        value = row[0]
            finally:
                conn.close()
        except Exception:
            pass
    _SYNC_CACHE[key] = value
    _SYNC_TS[key] = now
    return value
