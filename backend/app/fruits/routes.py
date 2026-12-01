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

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from ..config import get_settings
from ..db import get_db
from . import google_oauth
from .connections import ConnectionError_, ConnectionVault
from .netguard import UnsafeUrl, assert_public_https
from .store import FruitStore, InMemoryFruitStore, MongoFruitStore
from .templates import UnknownTemplate, catalog, instantiate
from .users import UserError, create_user, hash_token, rotate_token

router = APIRouter()
_memory = InMemoryFruitStore()
COOKIE = "wk_auth"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def fruit_store() -> FruitStore:
    return _memory if get_settings().store == "memory" else MongoFruitStore(get_db())


def today() -> str:
    return datetime.now(ZoneInfo(get_settings().timezone)).date().isoformat()


@dataclass(frozen=True)
class Principal:
    user_id: str
    is_admin: bool


async def current_user(
    authorization: str = Header(default=""), wk_auth: str = Cookie(default="")
) -> Principal:
    cfg = get_settings()
    bearer = authorization[7:] if authorization.startswith("Bearer ") else ""
    token = bearer or wk_auth
    if token and secrets.compare_digest(token, cfg.api_token):
        return Principal(cfg.default_user_id, True)
    if token:
        row = await fruit_store().find_user_by_token_hash(hash_token(token))
        if row:
            return Principal(row["user_id"], False)
    raise HTTPException(status_code=401, detail="bad token")


async def admin_only(who: Principal = Depends(current_user)) -> Principal:
    if not who.is_admin:
        raise HTTPException(status_code=403, detail="admin only")
    return who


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


@router.post("/admin/users")
async def admin_create_user(body: NewUser, _: Principal = Depends(admin_only)) -> dict:
    try:
        token = await create_user(fruit_store(), body.user_id, body.name)
    except UserError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"user_id": body.user_id, "token": token, "note": "shown once; store it with the person"}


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
