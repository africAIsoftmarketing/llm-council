"""Async SQLAlchemy 2.x database layer for LLM Council monetization (v9).

Holds users, credit_transactions, app_settings. Conversations remain in
storage.py (psycopg2, same Postgres) to keep council.py untouched.
"""

import os
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    String, Integer, Boolean, Text, DateTime, ForeignKey, func, select, update, text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _async_database_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise RuntimeError("DATABASE_URL is required for the monetization layer")
    # Normalize to asyncpg driver.
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    # asyncpg doesn't accept libpq sslmode in the query string; strip it.
    if "?" in url:
        base, _, query = url.partition("?")
        parts = [p for p in query.split("&") if not p.startswith("sslmode")]
        url = base + ("?" + "&".join(parts) if parts else "")
    return url


engine = create_async_engine(_async_database_url(), pool_size=5, max_overflow=10, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Sign-in identities: at least one is set. NULL = not linked to that provider.
    google_sub: Mapped[Optional[str]] = mapped_column(Text, unique=True, nullable=True)
    microsoft_sub: Mapped[Optional[str]] = mapped_column(Text, unique=True, nullable=True)
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(Text)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, nullable=False, default="user")
    credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    def public_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "email": self.email,
            "display_name": self.display_name,
            "avatar_url": self.avatar_url,
            "role": self.role,
            "credits": self.credits,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # purchase|usage|admin_grant|refund
    paypal_order_id: Mapped[Optional[str]] = mapped_column(Text)
    paypal_capture_id: Mapped[Optional[str]] = mapped_column(Text)
    # v46 Chariow: the Chariow sale id (sal_...). Unique when set (partial
    # index uq_credit_tx_chariow_sale) so a sale can never be credited twice.
    chariow_sale_id: Mapped[Optional[str]] = mapped_column(Text)
    conversation_id: Mapped[Optional[str]] = mapped_column(Text)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)

    def public_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "user_id": str(self.user_id),
            "amount": self.amount,
            "kind": self.kind,
            "paypal_order_id": self.paypal_order_id,
            "chariow_sale_id": self.chariow_sale_id,
            "provider": "chariow" if self.chariow_sale_id else ("paypal" if self.paypal_order_id else None),
            "conversation_id": self.conversation_id,
            "reason": self.reason,
            "balance_after": self.balance_after,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ChariowCheckout(Base):
    """v46 — one row per Chariow checkout started from the app (or per sale
    received by Pulse for a purchase made directly on the Chariow store).

    `ref` is our own id: it goes into Chariow's custom_metadata and into the
    redirect URL, so the return page and the Pulse can both find the row.
    """
    __tablename__ = "chariow_checkouts"

    ref: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    pack_id: Mapped[str] = mapped_column(Text, nullable=False)
    product_id: Mapped[str] = mapped_column(Text, nullable=False)
    sale_id: Mapped[Optional[str]] = mapped_column(Text, unique=True)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_amount: Mapped[str] = mapped_column(Text, nullable=False)  # numeric text
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    # initiated | awaiting_payment | credited | failed | abandoned | amount_mismatch | error
    status: Mapped[str] = mapped_column(Text, nullable=False, default="initiated")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="app")  # app | store
    detail: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    credited_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    def public_dict(self) -> Dict[str, Any]:
        return {
            "ref": str(self.ref),
            "user_id": str(self.user_id),
            "pack_id": self.pack_id,
            "product_id": self.product_id,
            "sale_id": self.sale_id,
            "credits": self.credits,
            "expected_amount": self.expected_amount,
            "currency": self.currency,
            "status": self.status,
            "source": self.source,
            "detail": self.detail,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "credited_at": self.credited_at.isoformat() if self.credited_at else None,
        }


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("users.id"))


class RunCost(Base):
    """One row per council run — real OpenRouter cost captured inline from
    usage.cost (Usage Accounting). Used for app-level cost analytics."""
    __tablename__ = "run_costs"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("users.id"))
    conversation_id: Mapped[Optional[str]] = mapped_column(Text)
    breakdown: Mapped[Any] = mapped_column(JSONB, nullable=False, default=dict)  # {model_id: {cost, tokens}}
    total_cost: Mapped[str] = mapped_column(Text, nullable=False, default="0")  # numeric text for precision
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)

    def public_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "user_id": str(self.user_id) if self.user_id else None,
            "conversation_id": self.conversation_id,
            "breakdown": self.breakdown or {},
            "total_cost": float(self.total_cost or 0),
            "total_tokens": self.total_tokens or 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


async def init_db():
    """Create tables and the partial unique index for idempotent purchases."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_tx_paypal_order "
            "ON credit_transactions (paypal_order_id) WHERE paypal_order_id IS NOT NULL"
        ))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_run_costs_created_at ON run_costs (created_at DESC)"
        ))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_run_costs_user_id ON run_costs (user_id)"
        ))
        # v45 Microsoft sign-in. Same change as migration 0002; repeated here
        # (idempotent) so the app never starts on a users table without it.
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS microsoft_sub TEXT"))
        await conn.execute(text("ALTER TABLE users ALTER COLUMN google_sub DROP NOT NULL"))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_microsoft_sub ON users (microsoft_sub)"
        ))
        # v46 Chariow. Same change as migration 0003 (idempotent). The
        # chariow_checkouts table itself comes from create_all above.
        await conn.execute(text(
            "ALTER TABLE credit_transactions ADD COLUMN IF NOT EXISTS chariow_sale_id TEXT"
        ))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_tx_chariow_sale "
            "ON credit_transactions (chariow_sale_id) WHERE chariow_sale_id IS NOT NULL"
        ))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_chariow_checkouts_user ON chariow_checkouts (user_id, created_at DESC)"
        ))


async def record_run_cost(
    session: AsyncSession,
    user_id: Optional[uuid.UUID],
    conversation_id: Optional[str],
    breakdown: Dict[str, Any],
    total_cost: float,
    total_tokens: int,
) -> None:
    """Persist a council-run cost record. Best-effort; caller commits."""
    session.add(RunCost(
        user_id=user_id,
        conversation_id=conversation_id,
        breakdown=breakdown or {},
        total_cost=str(total_cost or 0),
        total_tokens=int(total_tokens or 0),
    ))


# ===================== Credit primitives (atomic) =====================

async def credit_user(
    session: AsyncSession,
    user_id: uuid.UUID,
    amount: int,
    kind: str,
    *,
    paypal_order_id: Optional[str] = None,
    paypal_capture_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    reason: Optional[str] = None,
    chariow_sale_id: Optional[str] = None,
) -> Optional[int]:
    """Add credits (positive) and log a transaction in the same SQL transaction.

    Returns the new balance, or None if a duplicate paypal_order_id or
    chariow_sale_id was detected.
    """
    if chariow_sale_id:
        existing = await session.scalar(
            select(CreditTransaction.id).where(CreditTransaction.chariow_sale_id == chariow_sale_id)
        )
        if existing:
            return None
    if paypal_order_id:
        existing = await session.scalar(
            select(CreditTransaction.id).where(CreditTransaction.paypal_order_id == paypal_order_id)
        )
        if existing:
            return None
    row = await session.execute(
        update(User).where(User.id == user_id)
        .values(credits=User.credits + amount)
        .returning(User.credits)
    )
    new_balance = row.scalar_one()
    session.add(CreditTransaction(
        user_id=user_id, amount=amount, kind=kind,
        paypal_order_id=paypal_order_id, paypal_capture_id=paypal_capture_id,
        chariow_sale_id=chariow_sale_id,
        conversation_id=conversation_id, reason=reason, balance_after=new_balance,
    ))
    return new_balance


async def debit_user(
    session: AsyncSession,
    user_id: uuid.UUID,
    cost: int,
    *,
    conversation_id: Optional[str] = None,
    kind: str = "usage",
) -> Optional[int]:
    """Atomic debit: UPDATE ... WHERE credits >= cost. Returns new balance or None
    if insufficient funds (0 rows affected)."""
    row = await session.execute(
        update(User)
        .where(User.id == user_id, User.credits >= cost)
        .values(credits=User.credits - cost)
        .returning(User.credits)
    )
    new_balance = row.scalar_one_or_none()
    if new_balance is None:
        return None
    session.add(CreditTransaction(
        user_id=user_id, amount=-cost, kind=kind,
        conversation_id=conversation_id, balance_after=new_balance,
    ))
    return new_balance
