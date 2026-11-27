"""PromptParfait / PromptPerfect — prompt engineering before the council.

The user writes a request, picks a theme, and a (free by default) OpenRouter
model rewrites it into a prompt optimised for AI Delphi Council's 3-stage
deliberation (independent answers -> anonymous peer ranking -> chairman
synthesis). The improved prompt goes back to the user, who edits it and sends it
to the council through the normal, unchanged pipeline (credits included).

This module is self-contained: it does not touch council.py nor the council
OpenRouter client; it only reuses the API key resolution (get_api_key).

Admin settings key ``prompt_perfect`` (Administration → PromptParfait):
    enabled               bool   show the tool to users
    model                 str    OpenRouter model id (default "openrouter/free")
    fallback_models       list   extra models tried in order (free ones only)
    rate_limit_per_hour   int    improvements per user per rolling hour
    max_input_chars       int    longest request accepted
    timeout_seconds       int    OpenRouter timeout
    deny_data_collection  bool   only route to providers that do not store/train
    themes_override       list|None  custom theme catalogue (None = code defaults)
"""

import asyncio
import os
import re
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

try:
    from .auth import get_current_user, get_current_admin
    from .db import User
    from . import settings_store
    from .config_manager import get_api_key
    from .promptperfect_themes import DEFAULT_THEMES, GROUPS
except ImportError:
    from auth import get_current_user, get_current_admin
    from db import User
    import settings_store
    from config_manager import get_api_key
    from promptperfect_themes import DEFAULT_THEMES, GROUPS

router = APIRouter(prefix="/api/prompt-perfect", tags=["prompt-perfect"])

# Overridable for local tests only (points at a fake OpenRouter).
OPENROUTER_CHAT_URL = os.environ.get(
    "PROMPT_PERFECT_API_URL", "https://openrouter.ai/api/v1/chat/completions"
)
APP_REFERER = os.environ.get("APP_PUBLIC_URL", "https://aidelphicouncil.app")

SETTINGS_KEY = "prompt_perfect"
DEFAULT_SETTINGS: Dict[str, Any] = {
    "enabled": True,
    "model": "openrouter/free",
    "fallback_models": [],
    "rate_limit_per_hour": 10,
    "max_input_chars": 6000,
    "timeout_seconds": 60,
    "deny_data_collection": False,
    "themes_override": None,
}
# OpenRouter caps free models at 20 requests/minute for the whole account (one
# API key for the whole app), so keep a margin for everybody.
GLOBAL_LIMIT_PER_MINUTE = 15
MAX_DETAILS_CHARS = 600


# ===================== Settings =====================
def _clamp_int(value: Any, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


def _is_free_model(model_id: str) -> bool:
    return model_id == "openrouter/free" or model_id.endswith(":free")


def _normalize_themes(raw: Any) -> Optional[List[Dict[str, Any]]]:
    if not isinstance(raw, list):
        return None
    out, seen = [], set()
    for t in raw:
        if not isinstance(t, dict):
            continue
        tid = re.sub(r"[^a-z0-9_\-]", "", str(t.get("id", "")).strip().lower())[:40]
        if not tid or tid in seen:
            continue
        label = t.get("label") if isinstance(t.get("label"), dict) else {}
        fr = str(label.get("fr") or label.get("en") or tid)[:80]
        en = str(label.get("en") or label.get("fr") or tid)[:80]
        group = str(t.get("group") or "general")
        out.append({
            "id": tid,
            "emoji": str(t.get("emoji") or "✨")[:8],
            "group": group if group in GROUPS else "general",
            "label": {"fr": fr, "en": en},
            "guidance": str(t.get("guidance") or "")[:1500],
        })
        seen.add(tid)
    return out or None


def normalize_settings(raw: Any) -> Dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    model = str(raw.get("model") or DEFAULT_SETTINGS["model"]).strip()[:120]
    fallbacks = raw.get("fallback_models") or []
    if isinstance(fallbacks, str):
        fallbacks = [f.strip() for f in fallbacks.split(",")]
    # Fallbacks are restricted to free models so a fallback never bills credits.
    fallbacks = [str(f).strip() for f in fallbacks if str(f).strip() and _is_free_model(str(f).strip())][:4]
    return {
        "enabled": bool(raw.get("enabled", DEFAULT_SETTINGS["enabled"])),
        "model": model,
        "fallback_models": [f for f in fallbacks if f != model],
        "rate_limit_per_hour": _clamp_int(raw.get("rate_limit_per_hour"), 10, 0, 500),
        "max_input_chars": _clamp_int(raw.get("max_input_chars"), 6000, 200, 30000),
        "timeout_seconds": _clamp_int(raw.get("timeout_seconds"), 60, 10, 180),
        "deny_data_collection": bool(raw.get("deny_data_collection", False)),
        "themes_override": _normalize_themes(raw.get("themes_override")),
    }


async def _settings() -> Dict[str, Any]:
    return normalize_settings(await settings_store.get_setting(SETTINGS_KEY, DEFAULT_SETTINGS))


def _themes(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    return cfg.get("themes_override") or DEFAULT_THEMES


# ===================== Rate limiting (single web worker: in-memory) =====================
_user_hits: Dict[str, Deque[float]] = defaultdict(deque)
_global_hits: Deque[float] = deque()
_rl_lock = asyncio.Lock()


def _prune(q: Deque[float], window: float, now: float) -> None:
    while q and now - q[0] > window:
        q.popleft()


def _remaining(user_id: str, limit: int, now: Optional[float] = None) -> int:
    now = now or time.time()
    q = _user_hits.get(user_id)
    if q is not None:
        _prune(q, 3600, now)
    return max(0, limit - (len(q) if q else 0))


async def _take_slot(user_id: str, limit: int) -> int:
    """Reserve one use; raise 429 when the user or the app is over its limit."""
    async with _rl_lock:
        now = time.time()
        q = _user_hits[user_id]
        _prune(q, 3600, now)
        if len(q) >= limit:
            retry = int(3600 - (now - q[0])) + 1 if q else 3600
            raise HTTPException(status_code=429, detail={"code": "pp_user_limit", "retry_after": retry})
        _prune(_global_hits, 60, now)
        if len(_global_hits) >= GLOBAL_LIMIT_PER_MINUTE:
            raise HTTPException(status_code=429, detail={"code": "pp_busy", "retry_after": 30})
        q.append(now)
        _global_hits.append(now)
        return max(0, limit - len(q))


async def _refund_slot(user_id: str) -> None:
    """Failures caused upstream must not eat the user's hourly quota."""
    async with _rl_lock:
        q = _user_hits.get(user_id)
        if q:
            q.pop()


# ===================== Language detection (lightweight, no dependency) =====================
_FR_WORDS = set("le la les des une un est sont pour avec que qui dans sur pas ne vous nous je tu il elle "
                "mon ma mes ce cette ces du au aux et ou mais donc car comment quel quelle quels pourquoi "
                "faire être avoir peux veux selon entre aussi très plus moins".split())
_EN_WORDS = set("the a an is are was were for with that this these those you we i he she it my our "
                "of to in on and or but so how what which why when where do does can could should would "
                "will be have has please make between also very more less".split())


def detect_language(text: str) -> Optional[str]:
    """Return 'fr' or 'en' when the text is clearly one of them, else None."""
    if not text:
        return None
    words = re.findall(r"[a-zàâäçéèêëîïôöùûüÿœæ']+", text.lower())
    if len(words) < 3:
        return None
    fr = sum(1 for w in words if w in _FR_WORDS) + 2 * len(re.findall(r"[àâçéèêëîïôùûœ]", text.lower()))
    en = sum(1 for w in words if w in _EN_WORDS)
    if fr >= 2 and fr >= 1.5 * en:
        return "fr"
    if en >= 2 and en >= 1.5 * fr:
        return "en"
    return None


_LANG_NAMES = {"fr": "French", "en": "English"}


# ===================== Prompt engineering =====================
SYSTEM_PROMPT = """You are PromptParfait, an expert prompt engineer for "AI Delphi Council".

How AI Delphi Council works — the prompt you write is sent unchanged to it:
1. Several different LLMs (the council members) each answer the prompt independently.
2. Each member then anonymously evaluates and ranks the other members' answers.
3. A chairman model synthesises the best final answer from all answers and rankings.

Your job: rewrite the user's request into ONE optimised prompt for this council.

Rules:
1. Preserve the user's intent and every concrete fact they gave (numbers, names, tickers, code, data, quotes) verbatim. Never invent facts, data or results.
2. The council answers in a single pass and cannot ask follow-up questions. Where essential information is missing, insert a clearly marked placeholder such as [{placeholder}: …] or instruct the members to state their assumptions explicitly.
3. Structure the prompt with short labelled sections, adapted to the size of the request: Role/expertise; Context; Objective; Tasks (numbered steps); Constraints & scope; Expected output format; Evaluation criteria.
4. Make the members' answers comparable so peer ranking is meaningful: impose a common output structure, units and level of detail, and state the evaluation criteria (accuracy, rigour, completeness, practicality…).
5. Ask each member to give a confidence level and its main uncertainties or limits.
6. Apply the domain guidance for the selected theme.
7. Be proportionate: a simple question gets a compact prompt (about 120 words); a complex request may be longer but stays under about 450 words.
8. Address the council members directly ("you"), not the user. Do not answer the request yourself.
9. LANGUAGE: write the whole improved prompt in {language}. Keep code, tickers, product names and formulas unchanged.
10. Safety: if part of the request is harmful or illegal, do not optimise that part; keep only a safe, legitimate version.
11. Output ONLY the improved prompt, between <improved_prompt> and </improved_prompt>. No preamble, no commentary."""

USER_TEMPLATE = """Theme: {theme_label}
Domain guidance: {guidance}
Additional details from the user: {details}

Original request (between the markers):
<<<
{prompt}
>>>"""

_TAG_RE = re.compile(r"<improved_prompt>\s*(.*?)\s*(?:</improved_prompt>|$)", re.S | re.I)
_PREAMBLE_RE = re.compile(
    r"^\s*(?:here(?:'s| is) (?:the|your|an) (?:improved|optimi[sz]ed|rewritten) prompt[^\n]*:|"
    r"voici (?:le|votre|un) prompt (?:amélioré|optimisé|réécrit)[^\n]*:|"
    r"(?:improved|optimi[sz]ed) prompt\s*:|prompt (?:amélioré|optimisé)\s*:)\s*",
    re.I,
)
_THINK_RE = re.compile(r"<think>.*?</think>", re.S | re.I)


def extract_prompt(content: str) -> str:
    text = _THINK_RE.sub("", content or "").strip()
    m = _TAG_RE.search(text)
    if m:
        text = m.group(1)
    text = _PREAMBLE_RE.sub("", text).strip()
    # Unwrap a single fenced block that wraps the whole answer.
    fence = re.fullmatch(r"```[a-zA-Z]*\n(.*?)\n```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    return text.strip().strip('"').strip()


def build_messages(prompt: str, theme: Dict[str, Any], details: str, lang: Optional[str],
                   ui_lang: str, strict_language: bool = False) -> List[Dict[str, str]]:
    language = _LANG_NAMES.get(lang or "", "the same language as the original request")
    placeholder = "à préciser" if (lang or ui_lang) == "fr" else "to specify"
    system = SYSTEM_PROMPT.format(language=language, placeholder=placeholder)
    if strict_language and lang in _LANG_NAMES:
        system += (f"\n\nIMPORTANT: your previous answer was not in {_LANG_NAMES[lang]}. "
                   f"Write every sentence of the improved prompt in {_LANG_NAMES[lang]}.")
    label = theme["label"].get("en") or theme["label"].get("fr") or theme["id"]
    user = USER_TEMPLATE.format(
        theme_label=label,
        guidance=theme.get("guidance") or "Apply general best practice.",
        details=details.strip() or "none",
        prompt=prompt.strip(),
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ===================== OpenRouter call =====================
class UpstreamError(Exception):
    def __init__(self, code: str, status: int = 502):
        super().__init__(code)
        self.code = code
        self.status = status


async def call_openrouter(messages: List[Dict[str, str]], cfg: Dict[str, Any]) -> Dict[str, Any]:
    api_key = get_api_key()
    if not api_key:
        raise UpstreamError("pp_not_configured", 503)
    payload: Dict[str, Any] = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 1800,
    }
    if cfg["fallback_models"]:
        payload["models"] = [cfg["model"], *cfg["fallback_models"]]
    if cfg["deny_data_collection"]:
        payload["provider"] = {"data_collection": "deny"}
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": APP_REFERER,
        "X-Title": "AI Delphi Council - PromptParfait",
    }
    try:
        async with httpx.AsyncClient(timeout=cfg["timeout_seconds"]) as client:
            r = await client.post(OPENROUTER_CHAT_URL, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise UpstreamError("pp_timeout", 504)
    except httpx.HTTPError:
        raise UpstreamError("pp_upstream_error", 502)
    if r.status_code == 429:
        raise UpstreamError("pp_upstream_rate_limited", 503)
    if r.status_code == 402:
        raise UpstreamError("pp_upstream_credits", 503)
    if r.status_code == 404:
        raise UpstreamError("pp_no_model", 503)
    if r.status_code >= 400:
        raise UpstreamError("pp_upstream_error", 502)
    try:
        data = r.json()
        if data.get("error"):
            code = (data["error"] or {}).get("code")
            raise UpstreamError("pp_upstream_rate_limited" if code == 429 else "pp_upstream_error", 503)
        content = data["choices"][0]["message"].get("content") or ""
    except UpstreamError:
        raise
    except Exception:
        raise UpstreamError("pp_upstream_error", 502)
    return {"content": content, "model": data.get("model") or cfg["model"]}


# ===================== Routes =====================
class ImproveRequest(BaseModel):
    prompt: str
    theme: str = "auto"
    details: str = ""
    ui_lang: str = "fr"


def _public_themes(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [{k: t[k] for k in ("id", "emoji", "group", "label")} for t in _themes(cfg)]


@router.get("/config")
async def get_config(user: User = Depends(get_current_user)):
    cfg = await _settings()
    return {
        "enabled": cfg["enabled"],
        "themes": _public_themes(cfg),
        "groups": GROUPS,
        "max_input_chars": cfg["max_input_chars"],
        "rate_limit_per_hour": cfg["rate_limit_per_hour"],
        "remaining": _remaining(str(user.id), cfg["rate_limit_per_hour"]),
        "free_model": _is_free_model(cfg["model"]),
        "deny_data_collection": cfg["deny_data_collection"],
    }


@router.post("/improve")
async def improve(body: ImproveRequest, user: User = Depends(get_current_user)):
    cfg = await _settings()
    if not cfg["enabled"]:
        raise HTTPException(status_code=403, detail={"code": "pp_disabled"})
    prompt = (body.prompt or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail={"code": "pp_empty_prompt"})
    if len(prompt) > cfg["max_input_chars"]:
        raise HTTPException(status_code=413, detail={"code": "pp_too_long", "max": cfg["max_input_chars"]})
    themes = {t["id"]: t for t in _themes(cfg)}
    theme = themes.get(body.theme) or themes.get("auto") or next(iter(themes.values()))
    details = (body.details or "")[:MAX_DETAILS_CHARS]
    ui_lang = body.ui_lang if body.ui_lang in _LANG_NAMES else "fr"
    # The request's own language wins; the UI language is only a fallback.
    lang = detect_language(prompt) or (None if len(prompt.split()) >= 6 else ui_lang)

    uid = str(user.id)
    remaining = await _take_slot(uid, cfg["rate_limit_per_hour"])
    started = time.time()
    try:
        result = await call_openrouter(build_messages(prompt, theme, details, lang, ui_lang), cfg)
        improved = extract_prompt(result["content"])
        retried = False
        # Free models sometimes drift to English: one stricter retry.
        if improved and lang and detect_language(improved) not in (None, lang):
            retry = await call_openrouter(
                build_messages(prompt, theme, details, lang, ui_lang, strict_language=True), cfg)
            retry_text = extract_prompt(retry["content"])
            if retry_text:
                improved, result, retried = retry_text, retry, True
        if not improved:
            raise UpstreamError("pp_empty_response", 502)
    except UpstreamError as e:
        await _refund_slot(uid)
        print(f"[PromptParfait] user={uid} theme={theme['id']} failed: {e.code}")
        raise HTTPException(status_code=e.status, detail={"code": e.code})
    print(f"[PromptParfait] user={uid} theme={theme['id']} model={result['model']} "
          f"lang={lang} retried={retried} in {time.time() - started:.1f}s")
    return {
        "improved_prompt": improved,
        "theme": theme["id"],
        "language": lang or detect_language(improved) or ui_lang,
        "model": result["model"],
        "remaining": remaining,
    }


@router.get("/default-themes")
async def default_themes(admin: User = Depends(get_current_admin)):
    """Full default catalogue (with guidance) for the admin editor."""
    return {"themes": DEFAULT_THEMES, "groups": GROUPS}
