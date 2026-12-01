"""HTTP routes for fruits: a person's briefing, their fruit list, their connections, and the
admin routes that create accounts. One router, included by app/main.py.

Who is calling is decided here, once: the owner's token (API_TOKEN) is an admin and acts as the
default user; any other token is looked up by hash and acts as exactly one user. Every query
below is scoped to that user, and nothing takes a user id from the request body.
"""

import asyncio
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from ..config import get_settings
from ..db import get_db
from . import google_oauth
from .connections import ConnectionError_, ConnectionVault
from .netguard import UnsafeUrl, assert_public_https
from .passwords import MAX_LENGTH, verify_password
from .ratelimit import FailureLimiter
from .store import FruitStore, InMemoryFruitStore, MongoFruitStore
from .templates import UnknownTemplate, catalog, instantiate
from .users import (
    UserError, authenticate, create_user, hash_token, rotate_token, session_user, set_credentials,
    start_session,
)

router = APIRouter()
_memory = InMemoryFruitStore()
COOKIE = "wk_auth"  # the owner's link cookie, set by /go/<token>
SESSION = "ff_session"  # the sign-in cookie
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_limiter = FailureLimiter(max_failures=5, limits={"ip": 20})  # per account 5, per address 20


def fruit_store() -> FruitStore:
    return _memory if get_settings().store == "memory" else MongoFruitStore(get_db())


def today() -> str:
    return datetime.now(ZoneInfo(get_settings().timezone)).date().isoformat()


@dataclass(frozen=True)
class Principal:
    user_id: str
    is_admin: bool


def same_secret(a: str, b: str) -> bool:
    """Constant-time compare that does not raise on non-ASCII text."""
    return secrets.compare_digest(a.encode(), b.encode())


async def session_principal(token: str) -> Principal | None:
    row = await session_user(fruit_store(), token)
    return Principal(row["user_id"], bool(row.get("is_admin"))) if row else None


async def current_user(
    authorization: str = Header(default=""),
    wk_auth: str = Cookie(default=""),
    ff_session: str = Cookie(default=""),
) -> Principal:
    """Who is calling: the owner's token or link cookie, a person's own token, or a signed-in session."""
    cfg = get_settings()
    bearer = authorization[7:] if authorization.startswith("Bearer ") else ""
    token = bearer or wk_auth
    if token and same_secret(token, cfg.api_token):
        return Principal(cfg.default_user_id, True)
    if token:
        row = await fruit_store().find_user_by_token_hash(hash_token(token))
        if row:
            return Principal(row["user_id"], False)
    who = await session_principal(ff_session)
    if who:
        return who
    raise HTTPException(status_code=401, detail="not signed in")


async def admin_only(who: Principal = Depends(current_user)) -> Principal:
    if not who.is_admin:
        raise HTTPException(status_code=403, detail="admin only")
    return who


# sign in --------------------------------------------------------------------------------------


class Login(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=MAX_LENGTH)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")) or "?"


def _secure(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "") == "https"


def _set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        SESSION, token, max_age=60 * 60 * 24 * get_settings().session_days,
        httponly=True, samesite="lax", secure=_secure(request), path="/",
    )


@router.post("/auth/login")
async def login(body: Login, request: Request, response: Response) -> dict:
    """Sign in with an email and password. Wrong guesses are counted, and too many are refused."""
    email_key = f"email:{body.email.strip().lower()}"
    keys = (email_key, f"ip:{_client_ip(request)}")
    if _limiter.blocked(*keys):
        raise HTTPException(status_code=429, detail="too many tries; wait a few minutes")
    store = fruit_store()
    row = await authenticate(store, body.email, body.password)
    if row is None:
        _limiter.fail(*keys)
        raise HTTPException(status_code=401, detail="that email and password do not match")
    _limiter.clear(email_key)
    token = await start_session(store, row["user_id"], get_settings().session_days)
    _set_session_cookie(response, request, token)
    return {"user_id": row["user_id"], "name": row.get("name", ""), "is_admin": bool(row.get("is_admin"))}


@router.post("/auth/logout")
async def logout(response: Response, ff_session: str = Cookie(default="")) -> dict:
    if ff_session:
        await fruit_store().delete_session(hash_token(ff_session))
    response.delete_cookie(SESSION, path="/")
    return {"ok": True}


@router.get("/auth/me")
async def me(who: Principal = Depends(current_user), ff_session: str = Cookie(default="")) -> dict:
    row = await fruit_store().get_user(who.user_id) or {}
    return {
        "user_id": who.user_id, "name": row.get("name", ""), "email": row.get("email", ""),
        "is_admin": who.is_admin, "has_password": bool(row.get("password_hash")),
        "by_password": await session_principal(ff_session) is not None,  # false for the owner's link or token
    }


class PasswordChange(BaseModel):
    current: str = Field(max_length=MAX_LENGTH)
    new: str = Field(max_length=MAX_LENGTH)


@router.post("/auth/password")
async def change_password(
    body: PasswordChange, response: Response, request: Request, who: Principal = Depends(current_user)
) -> dict:
    """Change your own password. Every older sign-in of yours ends; this window gets a fresh one."""
    store = fruit_store()
    row = await store.get_user(who.user_id)
    if not row or not row.get("password_hash") or not verify_password(body.current, row["password_hash"]):
        raise HTTPException(status_code=401, detail="the current password is not right")
    try:
        await set_credentials(store, who.user_id, row["email"], body.new)
    except UserError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    token = await start_session(store, who.user_id, get_settings().session_days)
    _set_session_cookie(response, request, token)
    return {"ok": True}


def _vault() -> ConnectionVault:
    try:
        return ConnectionVault(get_settings().token_enc_key, fruit_store())
    except ConnectionError_ as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# briefing and fruit list ----------------------------------------------------------------------


@router.get("/fruits/today")
async def fruits_today(who: Principal = Depends(current_user)) -> dict:
    """This user's briefing for today: one section per fruit, plus what was skipped and why."""
    doc = await fruit_store().get_briefing(who.user_id, today())
    if doc is None:
        raise HTTPException(status_code=404, detail="no briefing for today yet")
    return doc


@router.get("/fruit-templates")
async def fruit_templates(_: Principal = Depends(current_user)) -> list[dict]:
    return catalog()


class FruitChoice(BaseModel):
    ask: str | None = Field(default=None, max_length=1000)
    enabled: bool = True


@router.get("/me/fruits")
async def my_fruits(who: Principal = Depends(current_user)) -> list[dict]:
    return await fruit_store().list_configs(who.user_id)


@router.put("/me/fruits/{kind}")
async def set_my_fruit(kind: str, body: FruitChoice, who: Principal = Depends(current_user)) -> dict:
    """Add a fruit from the catalog or change its ask. Only the ask and the on/off switch can be set."""
    try:
        manifest = instantiate(kind, who.user_id, body.ask, body.enabled)
    except UnknownTemplate:
        raise HTTPException(status_code=404, detail="no such fruit") from None
    dump = manifest.model_dump()
    await fruit_store().put_config(who.user_id, kind, dump)
    return dump


@router.delete("/me/fruits/{kind}")
async def remove_my_fruit(kind: str, who: Principal = Depends(current_user)) -> dict:
    await fruit_store().delete_config(who.user_id, kind)
    return {"ok": True}


# connections ----------------------------------------------------------------------------------


@router.get("/connect/google/start")
async def connect_google_start(who: Principal = Depends(current_user)) -> dict:
    """Begin connecting Google Calendar. Returns the Google sign-in address to open."""
    cfg = get_settings()
    if not (cfg.google_client_id and cfg.google_client_secret and cfg.google_redirect_uri):
        raise HTTPException(status_code=503, detail="Google sign-in is not configured on this server")
    verifier, challenge = google_oauth.new_pkce()
    state = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    await fruit_store().put_oauth_state(
        state, {"state": state, "user_id": who.user_id, "verifier": verifier, "expires_at": expires}
    )
    return {"url": google_oauth.build_auth_url(cfg.google_client_id, cfg.google_redirect_uri, state, challenge)}


@router.get("/connect/google/callback")
async def connect_google_callback(code: str = "", state: str = "", error: str = "") -> RedirectResponse:
    """Google sends the browser back here. The state value, not a login, says which user began it."""
    cfg = get_settings()
    row = await fruit_store().pop_oauth_state(state) if state else None
    if row is None:
        raise HTTPException(status_code=400, detail="unknown or already used sign-in state")
    expires = row["expires_at"]
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="sign-in expired; start again")
    if error or not code:
        return RedirectResponse("/?connect=cancelled", status_code=303)
    try:
        secret = await google_oauth.exchange_code(
            cfg.google_client_id, cfg.google_client_secret, cfg.google_redirect_uri, code, row["verifier"]
        )
    except google_oauth.GoogleAuthError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    await _vault().save(row["user_id"], "conn_gcal", secret, reason="connected Google Calendar")
    return RedirectResponse("/?connect=google", status_code=303)


class IcsLink(BaseModel):
    url: str = Field(max_length=2000)


@router.post("/me/connect/ics")
async def connect_ics(body: IcsLink, who: Principal = Depends(current_user)) -> dict:
    try:
        await asyncio.to_thread(assert_public_https, body.url)
    except UnsafeUrl as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await _vault().save(who.user_id, "conn_ics", {"url": body.url}, reason="connected calendar link")
    return {"ok": True}


class GmailLogin(BaseModel):
    user: str = Field(max_length=200)
    app_password: str = Field(min_length=8, max_length=100)


@router.post("/me/connect/gmail")
async def connect_gmail(body: GmailLogin, who: Principal = Depends(current_user)) -> dict:
    if not EMAIL.match(body.user):
        raise HTTPException(status_code=422, detail="that does not look like an email address")
    secret = {"user": body.user, "app_password": body.app_password.replace(" ", "")}
    await _vault().save(who.user_id, "conn_gmail", secret, reason="connected email subjects")
    return {"ok": True}


@router.delete("/connect/{ref}")
async def disconnect(ref: str, who: Principal = Depends(current_user)) -> dict:
    """Forget one connection. The stored secret is deleted, and the deletion is logged."""
    await _vault().revoke(who.user_id, ref)
    return {"ok": True}


@router.get("/connect/audit")
async def connection_audit(who: Principal = Depends(current_user)) -> list[dict]:
    """Who read which connection and why. Never holds a secret."""
    return await fruit_store().list_audit(who.user_id)


@router.get("/me/connections")
async def my_connections(who: Principal = Depends(current_user)) -> list[str]:
    """Which connections exist, by name only. Values are never returned."""
    return await fruit_store().list_secret_refs(who.user_id)


# admin: accounts for the people Eli sets up -------------------------------------------------------


class NewUser(BaseModel):
    user_id: str = Field(max_length=40)
    name: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=320)
    password: str = Field(default="", max_length=MAX_LENGTH)  # a first password; they can change it


@router.post("/admin/users")
async def admin_create_user(body: NewUser, _: Principal = Depends(admin_only)) -> dict:
    if bool(body.email) != bool(body.password):
        raise HTTPException(status_code=422, detail="give an email and a password together, or neither")
    store = fruit_store()
    try:
        token = await create_user(store, body.user_id, body.name)
        if body.email:
            await set_credentials(store, body.user_id, body.email, body.password, is_admin=False)
    except UserError as exc:
        if body.email and await store.get_user(body.user_id) and "already exists" not in str(exc):
            await store.delete_user_row(body.user_id)  # do not leave a half-made account behind
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    note = "the token is shown once; the person signs in with the email and password"
    return {"user_id": body.user_id, "token": token, "note": note}


class OwnerLogin(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=MAX_LENGTH)
    name: str = Field(default="", max_length=80)


@router.post("/admin/owner")
async def admin_set_owner_login(body: OwnerLogin, who: Principal = Depends(admin_only)) -> dict:
    """Give the owner account an email and password, so the owner can sign in like anyone else."""
    try:
        await set_credentials(
            fruit_store(), who.user_id, body.email, body.password, is_admin=True, name=body.name or None
        )
    except UserError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"ok": True, "user_id": who.user_id}


@router.get("/admin/users")
async def admin_list_users(_: Principal = Depends(admin_only)) -> list[dict]:
    return await fruit_store().list_users()


@router.post("/admin/users/{user_id}/token")
async def admin_rotate_token(user_id: str, _: Principal = Depends(admin_only)) -> dict:
    try:
        return {"user_id": user_id, "token": await rotate_token(fruit_store(), user_id)}
    except UserError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, who: Principal = Depends(admin_only)) -> dict:
    """Delete a person: their secrets and key (so backups become unreadable), fruits, briefings, account."""
    if user_id == who.user_id:
        raise HTTPException(status_code=422, detail="the owner account cannot be deleted here")
    store = fruit_store()
    if await store.get_user(user_id) is None:
        raise HTTPException(status_code=404, detail="no such user")
    await _vault().delete_user(user_id)
    await store.delete_user_data(user_id)
    await store.delete_user_row(user_id)
    return {"ok": True}
