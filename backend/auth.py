"""Google + Microsoft SSO (authlib) + JWT session cookie + auth dependencies.

REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
"""

import os
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

import jwt
from fastapi import APIRouter, Request, Response, HTTPException, Depends, Body
from fastapi.responses import RedirectResponse
from authlib.integrations.starlette_client import OAuth
from sqlalchemy import select, func

try:
    from .db import SessionLocal, User
except ImportError:
    from db import SessionLocal, User

router = APIRouter(prefix="/api/auth", tags=["auth"])

JWT_SECRET = os.environ.get("JWT_SECRET", "")
JWT_ALG = "HS256"
JWT_TTL_DAYS = 7
COOKIE_NAME = "council_session"

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
# Microsoft (Entra ID): work/school AND personal accounts (Outlook.com, Hotmail…)
# when MICROSOFT_TENANT = "common" (default). The button appears only when both
# MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET are set.
MICROSOFT_CLIENT_ID = os.environ.get("MICROSOFT_CLIENT_ID", "")
MICROSOFT_CLIENT_SECRET = os.environ.get("MICROSOFT_CLIENT_SECRET", "")
MICROSOFT_TENANT = os.environ.get("MICROSOFT_TENANT", "common")
MICROSOFT_METADATA_URL = os.environ.get(
    "MICROSOFT_METADATA_URL",
    f"https://login.microsoftonline.com/{MICROSOFT_TENANT}/v2.0/.well-known/openid-configuration",
)
MICROSOFT_GRAPH_ME_URL = os.environ.get("MICROSOFT_GRAPH_ME_URL", "https://graph.microsoft.com/v1.0/me")
# Tenant id Microsoft uses for every personal Microsoft account (Outlook.com, Hotmail, Live).
MSA_CONSUMER_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"
ADMIN_EMAILS = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}
DEV_AUTH = os.environ.get("DEV_AUTH", "0") == "1"

oauth = OAuth()
if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:
    oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )
if MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET:
    oauth.register(
        name="microsoft",
        client_id=MICROSOFT_CLIENT_ID,
        client_secret=MICROSOFT_CLIENT_SECRET,
        server_metadata_url=MICROSOFT_METADATA_URL,
        client_kwargs={"scope": "openid email profile User.Read"},
    )


def _public_base_url(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}"


def _make_jwt(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=JWT_TTL_DAYS)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def _set_session_cookie(response: Response, token: str):
    secure = os.environ.get("COOKIE_SECURE", "1") == "1"
    response.set_cookie(
        key=COOKIE_NAME, value=token, httponly=True, secure=secure,
        samesite="lax", max_age=JWT_TTL_DAYS * 24 * 3600, path="/",
    )


async def _upsert_user(google_sub: str, email: str, name: Optional[str], avatar: Optional[str]) -> User:
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.google_sub == google_sub))
        if user is None:
            user = await session.scalar(select(User).where(User.email == email))
        is_admin_email = email.lower() in ADMIN_EMAILS
        if user is None:
            user = User(
                google_sub=google_sub, email=email, display_name=name, avatar_url=avatar,
                role="admin" if is_admin_email else "user", is_active=True, credits=0,
            )
            session.add(user)
        else:
            user.google_sub = google_sub
            user.display_name = name or user.display_name
            user.avatar_url = avatar or user.avatar_url
            if is_admin_email and user.role != "admin":
                user.role = "admin"
            if not user.is_active:
                raise HTTPException(status_code=403, detail="account_disabled")
        user.last_login_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(user)
        return user


def _microsoft_enabled() -> bool:
    return bool(MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET)


@router.get("/providers")
async def providers():
    """Which sign-in buttons the login page shows."""
    return {"google": bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET), "microsoft": _microsoft_enabled()}


@router.get("/login")
async def login(request: Request):
    if not (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET):
        raise HTTPException(status_code=503, detail="Google OAuth non configuré (GOOGLE_CLIENT_ID manquant)")
    redirect_uri = _public_base_url(request) + "/api/auth/callback"
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/callback")
async def auth_callback(request: Request):
    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth error: {e}")
    userinfo = token.get("userinfo") or {}
    google_sub = userinfo.get("sub")
    email = userinfo.get("email")
    if not google_sub or not email:
        raise HTTPException(status_code=400, detail="No user info from Google")
    try:
        user = await _upsert_user(google_sub, email, userinfo.get("name"), userinfo.get("picture"))
    except HTTPException:
        return RedirectResponse(url="/login?error=account_disabled")
    resp = RedirectResponse(url="/")
    _set_session_cookie(resp, _make_jwt(user))
    return resp


# ===================== Microsoft =====================

def _ms_issuer_ok(claims, value) -> bool:
    """With the multi-tenant "common" endpoint the issuer embeds the user's tenant id."""
    tid = claims.get("tid")
    if not tid or not isinstance(value, str):
        return False
    if MICROSOFT_TENANT not in ("common", "organizations", "consumers") and tid != MICROSOFT_TENANT:
        return False
    base = MICROSOFT_METADATA_URL.split("/v2.0/")[0].rsplit("/", 1)[0]  # e.g. https://login.microsoftonline.com
    return value == f"{base}/{tid}/v2.0"


def _ms_email_verified(claims: dict) -> bool:
    """Microsoft does not guarantee the email of work accounts. Trust it when the
    account is a personal Microsoft account, or the tenant owns the email domain
    (optional claim xms_edov, enabled in Entra → Token configuration)."""
    if claims.get("tid") == MSA_CONSUMER_TENANT:
        return True
    edov = claims.get("xms_edov")
    return edov is True or str(edov).lower() in ("1", "true")


async def _upsert_microsoft_user(ms_sub: str, email: str, name: Optional[str]) -> User:
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.microsoft_sub == ms_sub))
        if user is None:
            # Same person already signed up with Google: link to that account.
            user = await session.scalar(select(User).where(func.lower(User.email) == email.lower()))
        is_admin_email = email.lower() in ADMIN_EMAILS
        if user is None:
            user = User(
                microsoft_sub=ms_sub, email=email, display_name=name, avatar_url=None,
                role="admin" if is_admin_email else "user", is_active=True, credits=0,
            )
            session.add(user)
        else:
            if not user.is_active:
                raise HTTPException(status_code=403, detail="account_disabled")
            user.microsoft_sub = ms_sub
            user.display_name = user.display_name or name
            if is_admin_email and user.role != "admin":
                user.role = "admin"
        user.last_login_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(user)
        return user


@router.get("/login/microsoft")
async def login_microsoft(request: Request):
    if not _microsoft_enabled():
        raise HTTPException(status_code=503, detail="Microsoft OAuth non configuré (MICROSOFT_CLIENT_ID manquant)")
    redirect_uri = _public_base_url(request) + "/api/auth/callback/microsoft"
    return await oauth.microsoft.authorize_redirect(request, redirect_uri, prompt="select_account")


@router.get("/callback/microsoft")
async def auth_callback_microsoft(request: Request):
    if not _microsoft_enabled():
        return RedirectResponse(url="/login?error=oauth_failed")
    if request.query_params.get("error"):
        # User cancelled on Microsoft's page, or the tenant refused consent.
        return RedirectResponse(url="/login?error=oauth_cancelled")
    try:
        token = await oauth.microsoft.authorize_access_token(
            request, claims_options={"iss": {"essential": True, "validate": _ms_issuer_ok}},
        )
    except Exception as e:
        print(f"[auth] Microsoft OAuth error: {e}")
        return RedirectResponse(url="/login?error=oauth_failed")
    claims = dict(token.get("userinfo") or {})
    ms_sub = claims.get("sub")
    # Lower-case like Google addresses, so both providers land on the same account.
    email = (claims.get("email") or "").strip().lower()
    if ms_sub and not email:
        # Some accounts only expose their address through Microsoft Graph.
        try:
            resp = await oauth.microsoft.get(MICROSOFT_GRAPH_ME_URL, token=token)
            me = resp.json() if resp.status_code == 200 else {}
            email = (me.get("mail") or "").strip().lower()
            claims.setdefault("name", me.get("displayName"))
        except Exception as e:
            print(f"[auth] Microsoft Graph /me failed: {e}")
    if not ms_sub or not email:
        return RedirectResponse(url="/login?error=no_email")
    if not _ms_email_verified(claims):
        return RedirectResponse(url="/login?error=email_unverified")
    try:
        user = await _upsert_microsoft_user(ms_sub, email, claims.get("name"))
    except HTTPException:
        return RedirectResponse(url="/login?error=account_disabled")
    resp = RedirectResponse(url="/")
    _set_session_cookie(resp, _make_jwt(user))
    return resp


@router.post("/dev-login")
async def dev_login(response: Response, body: dict = Body(...)):
    """Preview-only login without Google, gated by DEV_AUTH=1. Never enabled in prod."""
    if not DEV_AUTH:
        raise HTTPException(status_code=404, detail="Not found")
    email = (body.get("email") or "").strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="email required")
    name = body.get("name") or email.split("@")[0]
    user = await _upsert_user(f"dev:{email}", email, name, None)
    _set_session_cookie(response, _make_jwt(user))
    return user.public_dict()


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


# ===================== Dependencies =====================

async def get_current_user(request: Request) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="not_authenticated")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="invalid_token")
    async with SessionLocal() as session:
        user = await session.get(User, uuid.UUID(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="not_authenticated")
    return user


async def get_current_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="admin_required")
    return user


@router.get("/me")
async def me_real(user: User = Depends(get_current_user)):
    return user.public_dict()
