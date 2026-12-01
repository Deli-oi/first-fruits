"""Google sign-in, the calendar and Gmail fruits, and the connect routes. No network."""

import asyncio
import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import main
from app.fruits import FruitManifest, google_oauth
from app.fruits.connections import ConnectionVault
from app.fruits.handlers import GmailImapHandler, GoogleCalendarHandler, IcsCalendarHandler
from app.fruits.store import InMemoryFruitStore

ICS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:1
DTSTART:20261201T130000Z
DTEND:20261201T143000Z
SUMMARY:Chem lab
LOCATION:Science building
END:VEVENT
END:VCALENDAR
"""


def run(coro):
    return asyncio.run(coro)


def vault_and_store():
    store = InMemoryFruitStore()
    return ConnectionVault(Fernet.generate_key().decode(), store), store


def man(handler, secret_ref="conn_x", auth_type="oauth2"):
    return FruitManifest(
        name=handler, handler=handler, description="d", user_id="eli",
        auth={"type": auth_type, "secret_ref": secret_ref},
    )


# google oauth ---------------------------------------------------------------------------------


def test_pkce_challenge_matches_the_verifier():
    import base64
    import hashlib

    v, c = google_oauth.new_pkce()
    assert c == base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    assert len(v) >= 43


def test_auth_url_asks_only_for_read_only_calendar_and_a_refresh_token():
    q = parse_qs(urlparse(google_oauth.build_auth_url("cid", "https://x/cb", "st", "ch")).query)
    assert q["scope"] == [google_oauth.CALENDAR_SCOPE] and q["scope"][0].endswith("calendar.readonly")
    assert q["access_type"] == ["offline"] and q["code_challenge_method"] == ["S256"]
    assert q["state"] == ["st"]


def token_client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_exchange_code_returns_only_the_refresh_token():
    seen = {}

    def handler(req):
        seen.update(parse_qs(req.content.decode()))
        return httpx.Response(200, json={"access_token": "a", "refresh_token": "r1", "scope": "x"})

    out = run(google_oauth.exchange_code("cid", "sec", "https://x/cb", "code1", "ver1", token_client(handler)))
    assert out == {"refresh_token": "r1"}
    assert seen["code_verifier"] == ["ver1"] and seen["grant_type"] == ["authorization_code"]


def test_exchange_without_a_refresh_token_is_an_error():
    c = token_client(lambda r: httpx.Response(200, json={"access_token": "a"}))
    with pytest.raises(google_oauth.GoogleAuthError, match="no refresh token"):
        run(google_oauth.exchange_code("cid", "sec", "u", "c", "v", c))


def test_google_error_is_reported_without_leaking_the_body():
    c = token_client(lambda r: httpx.Response(400, json={"error": "invalid_grant", "error_description": "secret?"}))
    with pytest.raises(google_oauth.GoogleAuthError) as e:
        run(google_oauth.access_token("cid", "sec", "r", c))
    assert "invalid_grant" in str(e.value) and "secret?" not in str(e.value)


# google calendar fruit -------------------------------------------------------------------------


def calendar_transport():
    def handler(req):
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "tok"})
        assert req.headers["authorization"] == "Bearer tok"
        return httpx.Response(200, json={"items": [
            {"summary": "Chem lab", "location": "Science building",
             "start": {"dateTime": "2026-12-01T09:00:00-05:00"}, "end": {"dateTime": "2026-12-01T09:50:00-05:00"}},
            {"summary": "Dentist", "start": {"dateTime": "2026-12-01T09:30:00-05:00"},
             "end": {"dateTime": "2026-12-01T10:15:00-05:00"}},
            {"summary": "Holiday", "start": {"date": "2026-12-01"}, "end": {"date": "2026-12-02"}},
            {"summary": "Gone", "status": "cancelled", "start": {"dateTime": "2026-12-01T11:00:00-05:00"},
             "end": {"dateTime": "2026-12-01T12:00:00-05:00"}},
        ]})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_google_calendar_fruit_reads_today_and_logs_the_access():
    vault, store = vault_and_store()
    run(vault.save("eli", "conn_gcal", {"refresh_token": "r1"}))
    h = GoogleCalendarHandler(vault, lambda: "2026-12-01", "America/New_York", "cid", "sec", calendar_transport())
    m = man("google-calendar", "conn_gcal")
    assert run(h.preflight(m)) is None
    out = run(h.run(m))
    assert "09:00 to 09:50: Chem lab at Science building (overlaps another event)" in out.text
    assert "All day: Holiday" in out.text and "Gone" not in out.text
    assert any(e["action"] == "read" and "calendar" in e["reason"] for e in run(store.list_audit("eli")))


def test_google_calendar_preflight_explains_what_is_missing():
    vault, _ = vault_and_store()
    assert "vault" in run(GoogleCalendarHandler(None, lambda: "", "UTC", "c", "s").preflight(man("google-calendar")))
    assert "not configured" in run(GoogleCalendarHandler(vault, lambda: "", "UTC", "", "").preflight(man("google-calendar")))


def test_google_calendar_fruit_fails_clearly_when_not_connected():
    vault, _ = vault_and_store()
    h = GoogleCalendarHandler(vault, lambda: "2026-12-01", "UTC", "cid", "sec", calendar_transport())
    with pytest.raises(RuntimeError, match="not connected"):
        run(h.run(man("google-calendar", "conn_gcal")))


# ics and gmail fruits --------------------------------------------------------------------------


def test_ics_fruit_reads_the_private_link(monkeypatch):
    import app.fruits.handlers.calendar as cal

    async def fake_fetch(url, day, tz):
        assert url == "https://calendar.example/private.ics"
        from app.sources.calendar_ics import parse_day

        return parse_day(ICS, day, tz)

    monkeypatch.setattr(cal, "fetch_day", fake_fetch)
    vault, _ = vault_and_store()
    run(vault.save("eli", "conn_ics", {"url": "https://calendar.example/private.ics"}))
    out = run(IcsCalendarHandler(vault, lambda: "2026-12-01", "America/New_York").run(man("ics-calendar", "conn_ics", "api_key")))
    assert "08:00 to 09:30: Chem lab at Science building" in out.text


class FakeImap:
    def __init__(self, host):
        self.calls = []

    def login(self, u, p):
        assert (u, p) == ("eli@example.com", "app-pw")

    def select(self, box, readonly=False):
        assert readonly is True  # read-only, always

    def search(self, charset, crit):
        return "OK", [b"1 2"]

    def fetch(self, i, spec):
        assert "BODY.PEEK" in spec and "HEADER.FIELDS" in spec  # headers only, never the body
        subj = {b"1": "Intent to Offer", b"2": "Lab report due"}[i]
        return "OK", [(b"hdr", f"From: HR <hr@example.com>\r\nSubject: {subj}\r\n\r\n".encode())]

    def logout(self):
        pass


def test_gmail_fruit_reads_subjects_only():
    vault, _ = vault_and_store()
    run(vault.save("eli", "conn_gmail", {"user": "eli@example.com", "app_password": "app-pw"}))
    out = run(GmailImapHandler(vault, imap_cls=FakeImap).run(man("gmail-imap", "conn_gmail", "api_key")))
    assert "HR <hr@example.com>: Lab report due" in out.text and "Intent to Offer" in out.text
    assert out.data["count"] == 2


# connect routes --------------------------------------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    s = main.get_settings()
    for k, v in {
        "store": "memory", "api_token": "tok", "default_user_id": "eli",
        "google_client_id": "cid", "google_client_secret": "sec",
        "google_redirect_uri": "https://app.example/connect/google/callback",
        "token_enc_key": Fernet.generate_key().decode(),
    }.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(main, "_memory_fruits", InMemoryFruitStore())
    return TestClient(main.app, follow_redirects=False)


H = {"Authorization": "Bearer tok"}


def test_connect_start_needs_the_token_and_returns_a_google_address(client):
    assert client.get("/connect/google/start").status_code == 401
    url = client.get("/connect/google/start", headers=H).json()["url"]
    assert url.startswith("https://accounts.google.com/") and "code_challenge=" in url


def test_connect_start_says_so_when_google_is_not_configured(client, monkeypatch):
    monkeypatch.setattr(main.get_settings(), "google_client_id", "")
    assert client.get("/connect/google/start", headers=H).status_code == 503


def test_callback_stores_the_refresh_token_encrypted_and_logs_it(client, monkeypatch):
    async def fake_exchange(cid, sec, redirect, code, verifier, client=None):
        assert code == "good-code" and verifier
        return {"refresh_token": "r-secret"}

    monkeypatch.setattr(google_oauth, "exchange_code", fake_exchange)
    url = client.get("/connect/google/start", headers=H).json()["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    r = client.get(f"/connect/google/callback?code=good-code&state={state}")
    assert r.status_code == 303 and r.headers["location"] == "/?connect=google"
    stored = main._memory_fruits.secrets[("eli", "conn_gcal")]
    assert "r-secret" not in stored  # ciphertext only
    assert client.get("/connect/audit", headers=H).json()[0]["action"] == "save"
    # the state works once
    assert client.get(f"/connect/google/callback?code=good-code&state={state}").status_code == 400


def test_callback_rejects_unknown_state(client):
    assert client.get("/connect/google/callback?code=x&state=nope").status_code == 400
    assert client.get("/connect/google/callback?code=x").status_code == 400


def test_disconnect_deletes_the_secret_and_logs_it(client):
    run(ConnectionVault(main.get_settings().token_enc_key, main._memory_fruits).save("eli", "conn_gcal", {"refresh_token": "r"}))
    assert client.delete("/connect/conn_gcal", headers=H).json() == {"ok": True}
    assert ("eli", "conn_gcal") not in main._memory_fruits.secrets
    assert json.dumps(client.get("/connect/audit", headers=H).json()).count("delete") == 1
