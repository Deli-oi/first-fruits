"""Google sign-in for a fruit: authorization code flow with PKCE, read-only Calendar scope.

Scope note: calendar.readonly is a sensitive (not restricted) scope. It needs Google's brand
verification before more than 100 people can use it, but not the yearly security assessment that
Gmail's restricted scopes need. See reports/Multi user connector app risks.md.
"""

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"


class GoogleAuthError(Exception):
    pass


def new_pkce() -> tuple[str, str]:
    """A random verifier and its S256 challenge."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def build_auth_url(client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
    return AUTH_URL + "?" + urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": CALENDAR_SCOPE,
            "access_type": "offline",  # gives a refresh token
            "prompt": "consent",  # so a refresh token is returned again on reconnect
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )


async def _post(data: dict, client: httpx.AsyncClient | None) -> dict:
    owns = client is None
    client = client or httpx.AsyncClient(timeout=20)
    try:
        r = await client.post(TOKEN_URL, data=data)
    finally:
        if owns:
            await client.aclose()
    if r.status_code != 200:
        # Google's error body names the problem (invalid_grant, ...) and holds no secret.
        raise GoogleAuthError(f"google token endpoint returned {r.status_code}: {r.json().get('error', '?')}")
    return r.json()


async def exchange_code(
    client_id: str, client_secret: str, redirect_uri: str, code: str, verifier: str,
    client: httpx.AsyncClient | None = None,
) -> dict:
    body = await _post(
        {
            "client_id": client_id, "client_secret": client_secret, "redirect_uri": redirect_uri,
            "code": code, "code_verifier": verifier, "grant_type": "authorization_code",
        },
        client,
    )
    if not body.get("refresh_token"):
        raise GoogleAuthError("google returned no refresh token; reconnect and approve access again")
    return {"refresh_token": body["refresh_token"]}


async def access_token(
    client_id: str, client_secret: str, refresh_token: str, client: httpx.AsyncClient | None = None
) -> str:
    body = await _post(
        {
            "client_id": client_id, "client_secret": client_secret,
            "refresh_token": refresh_token, "grant_type": "refresh_token",
        },
        client,
    )
    return body["access_token"]
