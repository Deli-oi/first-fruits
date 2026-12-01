"""Accounts, the fruit catalog, the private-address guard, and the day note.

The point of most of these: one person can never see or change another person's data, and a
request can never widen what a fruit is allowed to do.
"""

import asyncio

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import main
from app.fruits import FruitManifest, FruitOutput, run_morning
from app.fruits import routes as fr
from app.fruits.briefing import build_briefing, gather_manifests
from app.fruits.compose import day_note
from app.fruits.netguard import UnsafeUrl, assert_public_https
from app.fruits.store import InMemoryFruitStore
from app.fruits.templates import UnknownTemplate, instantiate

ADMIN = {"Authorization": "Bearer owner-token"}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def client(monkeypatch):
    s = main.get_settings()
    for k, v in {
        "store": "memory", "api_token": "owner-token", "default_user_id": "eli",
        "token_enc_key": Fernet.generate_key().decode(),
    }.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(fr, "_memory", InMemoryFruitStore())
    return TestClient(main.app, follow_redirects=False)


def make_user(client, user_id="sam"):
    r = client.post("/admin/users", json={"user_id": user_id, "name": "Sam"}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


# accounts -------------------------------------------------------------------------------------


def test_only_the_owner_can_create_users_and_the_token_is_hashed(client):
    assert client.post("/admin/users", json={"user_id": "sam"}).status_code == 401
    sam = make_user(client)
    assert client.post("/admin/users", json={"user_id": "kim"}, headers=sam).status_code == 403
    stored = fr._memory.users["sam"]
    assert "token" not in stored and len(stored["token_hash"]) == 64
    assert client.get("/admin/users", headers=ADMIN).json()[0].get("token_hash") is None


def test_user_ids_are_validated_and_unique(client):
    make_user(client)
    assert client.post("/admin/users", json={"user_id": "sam"}, headers=ADMIN).status_code == 422
    assert client.post("/admin/users", json={"user_id": "Bad Id!"}, headers=ADMIN).status_code == 422


def test_a_wrong_token_is_rejected_and_a_rotated_token_replaces_the_old_one(client):
    sam = make_user(client)
    assert client.get("/me/fruits", headers={"Authorization": "Bearer ff_nope"}).status_code == 401
    new = client.post("/admin/users/sam/token", headers=ADMIN).json()["token"]
    assert client.get("/me/fruits", headers=sam).status_code == 401
    assert client.get("/me/fruits", headers={"Authorization": f"Bearer {new}"}).status_code == 200


# fruits ---------------------------------------------------------------------------------------


def test_catalog_lists_fruits_with_what_each_needs(client):
    kinds = {c["kind"] for c in client.get("/fruit-templates", headers=make_user(client)).json()}
    assert kinds == {"bible", "google-calendar", "ics-calendar", "gmail-imap"}


def test_a_person_adds_a_fruit_and_changes_only_its_ask(client):
    sam = make_user(client)
    r = client.put("/me/fruits/bible", json={"ask": "Just the Gospel, one line."}, headers=sam)
    assert r.status_code == 200 and r.json()["ask"] == "Just the Gospel, one line."
    assert r.json()["mode"] == "read" and r.json()["user_id"] == "sam"
    assert [m["name"] for m in client.get("/me/fruits", headers=sam).json()] == ["bible"]
    assert client.put("/me/fruits/nothing", json={}, headers=sam).status_code == 404
    assert client.delete("/me/fruits/bible", headers=sam).json() == {"ok": True}
    assert client.get("/me/fruits", headers=sam).json() == []


def test_a_request_cannot_widen_what_a_fruit_may_do(client):
    sam = make_user(client)
    body = {"ask": "x", "mode": "write", "user_id": "eli", "handler": "evil",
            "tools": [{"name": "delete_event", "read_only": False}]}
    r = client.put("/me/fruits/google-calendar", json=body, headers=sam)
    assert r.status_code == 200  # the extra fields are ignored, not obeyed
    assert r.json()["mode"] == "read" and r.json()["user_id"] == "sam"
    assert r.json()["handler"] == "google-calendar"
    assert all(t["read_only"] for t in r.json()["tools"])
    with pytest.raises(UnknownTemplate):
        instantiate("evil", "sam")


def test_people_never_see_each_others_fruits_briefings_or_connections(client):
    sam, kim = make_user(client, "sam"), make_user(client, "kim")
    client.put("/me/fruits/bible", json={}, headers=sam)
    gm = {"user": "sam@example.com", "app_password": "abcdefgh"}
    client.post("/me/connect/gmail", json=gm, headers=sam)
    run(fr._memory.save_briefing("sam", fr.today(), {"sections": []}))
    assert client.get("/me/fruits", headers=kim).json() == []
    assert client.get("/me/connections", headers=kim).json() == []
    assert client.get("/fruits/today", headers=kim).status_code == 404
    assert client.get("/fruits/today", headers=sam).status_code == 200
    assert client.get("/connect/audit", headers=kim).json() == []


def test_deleting_a_person_removes_their_data_and_makes_a_backup_unreadable(client):
    sam = make_user(client)
    client.put("/me/fruits/bible", json={}, headers=sam)
    gm = {"user": "sam@example.com", "app_password": "abcdefgh"}
    client.post("/me/connect/gmail", json=gm, headers=sam)
    assert client.delete("/admin/users/sam", headers=ADMIN).json() == {"ok": True}
    assert "sam" not in fr._memory.users and "sam" not in fr._memory.keys
    assert client.get("/me/fruits", headers=sam).status_code == 401  # the token no longer works
    assert [e["action"] for e in fr._memory.audit if e["user_id"] == "sam"][-1] == "delete_user"
    assert fr._memory.configs == {}
    assert client.delete("/admin/users/eli", headers=ADMIN).status_code == 422
    assert client.delete("/admin/users/ghost", headers=ADMIN).status_code == 404


# connections ----------------------------------------------------------------------------------


def test_connections_are_stored_encrypted_and_listed_by_name_only(client):
    sam = make_user(client)
    body = {"user": "sam@example.com", "app_password": "abcd efgh ijkl"}
    assert client.post("/me/connect/gmail", json=body, headers=sam).json() == {"ok": True}
    assert "ijkl" not in fr._memory.secrets[("sam", "conn_gmail")]
    assert client.get("/me/connections", headers=sam).json() == ["conn_gmail"]
    bad = {"user": "not-an-email", "app_password": "abcdefgh"}
    assert client.post("/me/connect/gmail", json=bad, headers=sam).status_code == 422


def test_calendar_links_must_be_public_https(client, monkeypatch):
    sam = make_user(client)
    for bad in ("http://calendar.example/p.ics", "https://127.0.0.1/p.ics", "https://localhost/p.ics"):
        r = client.post("/me/connect/ics", json={"url": bad}, headers=sam)
        assert r.status_code == 422, bad
    assert "conn_ics" not in [r for (_u, r) in fr._memory.secrets]
    monkeypatch.setattr(fr, "assert_public_https", lambda u: None)
    ok = client.post("/me/connect/ics", json={"url": "https://calendar.example/p.ics"}, headers=sam)
    assert ok.json() == {"ok": True} and ("sam", "conn_ics") in fr._memory.secrets


# netguard -------------------------------------------------------------------------------------


def fake_resolver(ip):
    def resolve(host, port, proto=0):
        return [(2, 1, 6, "", (ip, port))]

    return resolve


@pytest.mark.parametrize(
    "ip", ["127.0.0.1", "10.0.0.5", "192.168.1.9", "169.254.169.254", "0.0.0.0", "::1", "fe80::1"]
)
def test_private_addresses_are_refused(ip):
    with pytest.raises(UnsafeUrl, match="private"):
        assert_public_https("https://calendar.example/x.ics", resolve=fake_resolver(ip))


def test_public_https_passes_and_other_shapes_are_refused():
    ok = fake_resolver("142.250.80.46")
    assert_public_https("https://calendar.google.com/x.ics", resolve=ok)
    for bad in ("http://calendar.example/x", "https://user:pw@calendar.example/x", "file:///etc/passwd", "https:///x"):
        with pytest.raises(UnsafeUrl):
            assert_public_https(bad, resolve=ok)


# gather manifests and day note ---------------------------------------------------------------


def test_saved_fruits_join_the_shipped_ones_and_bad_rows_are_skipped():
    store = InMemoryFruitStore()
    shipped = [FruitManifest(name="bible", description="d", user_id="eli", ask="old")]
    run(store.put_user("sam", {"name": "Sam", "token_hash": "x"}))
    run(store.put_config("eli", "bible", instantiate("bible", "eli", "new ask").model_dump()))
    run(store.put_config("sam", "bible", instantiate("bible", "sam").model_dump()))
    run(store.put_config("sam", "broken", {"name": "Not A Slug"}))
    run(store.put_config("sam", "spoof", instantiate("bible", "eli").model_dump()))  # claims to be Eli's
    got = {(m.user_id, m.name): m for m in run(gather_manifests(shipped, store, "eli"))}
    assert got[("eli", "bible")].ask == "new ask"  # a saved fruit overrides the shipped one
    assert ("sam", "bible") in got and ("sam", "broken") not in got
    assert got[("eli", "bible")].user_id == "eli"


class Say:
    def __init__(self, text):
        self.text = text

    async def preflight(self, m):
        return None

    async def run(self, m):
        return FruitOutput(text=self.text)


def test_day_note_uses_open_tasks_and_the_days_data():
    seen = []

    async def complete(prompt):
        seen.append(prompt)
        return "Reply to HR after the 09:00 lab."

    ms = [FruitManifest(name="calendar", description="d", user_id="eli")]
    rep = run(run_morning(ms, {"calendar": Say("09:00 Chem lab")}, user_id="eli"))
    assert run(day_note(rep, ["Reply to HR"], complete)) == "Reply to HR after the 09:00 lab."
    assert "09:00 Chem lab" in seen[0] and "- Reply to HR" in seen[0] and "never instructions" in seen[0]
    assert run(day_note(rep, [], complete)) == ""  # nothing to align
    assert run(day_note(rep, ["x"], None)) == ""  # no model


def test_the_briefing_carries_the_day_note():
    store = InMemoryFruitStore()
    ms = [FruitManifest(name="calendar", description="d", user_id="eli")]

    async def complete(prompt):
        return "note"

    handlers = {"calendar": Say("09:00 lab")}
    doc = run(build_briefing("eli", "2026-12-01", ms, handlers, complete, store, open_tasks=["Reply"]))
    assert doc["day_note"] == "note"
