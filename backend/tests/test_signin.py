"""Sign-in: passwords, sessions, cross-site protection, lockout, reset links, and who can see what.

The browser always talks to https://testserver here, and the test client sends the Origin a browser
would, so the cross-site check passes unless a test deliberately breaks it.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import main
from app.fruits import breach, passwords
from app.fruits import routes as fr
from app.fruits.ratelimit import FailureLimiter, delay_after
from app.fruits.store import InMemoryFruitStore
from app.fruits.users import UserError, bootstrap_owner, hash_token, set_credentials
from app.seed import demo_issue

ORIGIN = "https://testserver"
OWNER = {"Authorization": "Bearer owner-token"}
PW = "a long passphrase 9"
COOKIE = "__Host-ff_session"


def run(coro):
    return asyncio.run(coro)


def browser(**kw) -> TestClient:
    return TestClient(main.app, base_url=ORIGIN, headers={"Origin": ORIGIN}, follow_redirects=False, **kw)


@pytest.fixture
def client(monkeypatch):
    s = main.get_settings()
    for k, v in {
        "store": "memory", "api_token": "owner-token", "default_user_id": "eli", "debug": False,
        "token_enc_key": Fernet.generate_key().decode(), "session_days": 30, "enable_go_link": True,
        "public_origin": "",
    }.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(fr, "_memory", InMemoryFruitStore())

    async def no_wait(_):
        return None

    monkeypatch.setattr(fr, "_sleep", no_wait)
    return browser()


def make(client, email="sam@example.com", user_id="sam", password=PW):
    body = {"user_id": user_id, "name": "Sam", "email": email, "password": password}
    r = client.post("/admin/users", json=body, headers=OWNER)
    assert r.status_code == 200, r.text


def signed_in(client, email="sam@example.com", user_id="sam", password=PW):
    make(client, email, user_id, password)
    c = browser()
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return c


def login(c, password=PW, email="sam@example.com", **kw):
    return c.post("/auth/login", json={"email": email, "password": password}, **kw)


# passwords ------------------------------------------------------------------------------------


def test_argon2id_with_owasp_minimum_parameters():
    h = passwords.hash_password(PW)
    assert h.startswith("$argon2id$") and "m=19456,t=2,p=1" in h and PW not in h
    assert passwords.hash_password(PW) != h  # salted
    assert passwords.verify_password(PW, h) and not passwords.verify_password("wrong passphrase 9", h)
    assert not passwords.verify_password(PW, "scrypt$16384$8$1$x$y") and not passwords.verify_password(PW, "")


def test_the_same_password_typed_two_ways_is_the_same_password():
    composed, decomposed = "café long passphrase", "café long passphrase"
    assert composed != decomposed
    assert passwords.verify_password(decomposed, passwords.hash_password(composed))


@pytest.mark.parametrize("bad", ["", "short", "only fourteen!", "x" * 201])
def test_the_length_rule_is_15_to_200_and_nothing_else(bad):
    with pytest.raises(passwords.WeakPassword):
        passwords.check_length(bad)


def test_no_composition_rules_so_plain_words_are_fine():
    passwords.check_length("correct horse battery staple")  # no digits, capitals or symbols
    passwords.check_length("a" * 15)  # only length is checked here; the leak list decides the rest


def test_an_old_weaker_hash_is_upgraded_at_the_next_sign_in(client):
    import argon2

    weak = argon2.PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PW)
    make(client)
    fr._memory.users["sam"]["password_hash"] = weak
    assert passwords.needs_rehash(weak)
    assert login(browser()).status_code == 200
    assert "m=19456,t=2,p=1" in fr._memory.users["sam"]["password_hash"]


# leaked passwords -----------------------------------------------------------------------------


def test_a_leaked_password_is_refused_when_it_is_set(client, monkeypatch):
    async def leaked(password, client=None):
        return 12345

    monkeypatch.setattr("app.fruits.breach.pwned_count", leaked)
    body = {"user_id": "sam", "email": "sam@example.com", "password": PW}
    r = client.post("/admin/users", json=body, headers=OWNER)
    assert r.status_code == 422 and "data leak" in r.json()["detail"] and "sam" not in fr._memory.users


def test_the_lookup_sends_only_five_characters_and_pads_the_answer(monkeypatch):
    import hashlib

    monkeypatch.undo()  # drop the autouse stub so the real function runs
    digest = hashlib.sha1(PW.encode()).hexdigest().upper()
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["pad"] = request.headers.get("add-padding")
        return httpx.Response(200, text=f"0018A45C4D1DEF81644B54AB7F969B88D65:3\n{digest[5:]}:42\n")

    c = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    assert run(breach.pwned_count(PW, c)) == 42
    assert seen["url"].endswith("/range/" + digest[:5]) and digest[5:] not in seen["url"] and seen["pad"] == "true"


def test_the_lookup_failing_does_not_stop_a_person_being_set_up(monkeypatch):
    monkeypatch.undo()

    def down(request):
        raise httpx.ConnectError("no network")

    c = httpx.AsyncClient(transport=httpx.MockTransport(down))
    assert run(breach.pwned_count(PW, c)) == 0


# the cookie -----------------------------------------------------------------------------------


def test_the_session_cookie_is_locked_down(client):
    make(client)
    r = login(browser(), email="SAM@Example.com ")
    raw = r.headers["set-cookie"]
    low = raw.lower()
    assert raw.startswith(COOKIE + "=") and "secure" in low and "httponly" in low and "samesite=lax" in low
    assert "path=/" in low and "domain" not in low and "max-age=2592000" in low


def test_local_development_uses_a_plain_cookie_name(client, monkeypatch):
    monkeypatch.setattr(main.get_settings(), "debug", True)
    make(client)
    r = login(browser())
    assert r.headers["set-cookie"].startswith("ff_session=") and "secure" not in r.headers["set-cookie"].lower()


def test_every_sign_in_gets_a_new_session(client):
    make(client)
    a, b = browser(), browser()
    login(a)
    login(b)
    assert a.cookies.get(COOKIE) != b.cookies.get(COOKIE) and len(fr._memory.sessions) == 2


def test_only_hashes_are_stored(client):
    c = signed_in(client)
    blob = repr(fr._memory.sessions) + repr(fr._memory.users)
    assert c.cookies.get(COOKIE) not in blob and PW not in blob


def test_sign_out_ends_that_session_and_sign_out_everywhere_ends_all(client):
    a = signed_in(client)
    b = browser()
    login(b)
    assert a.post("/auth/logout").json() == {"ok": True}
    assert a.get("/auth/me").status_code == 401 and b.get("/auth/me").status_code == 200
    c = browser()
    login(c)
    assert c.post("/auth/logout-all").json() == {"ok": True}
    assert b.get("/auth/me").status_code == 401 and c.get("/auth/me").status_code == 401


def test_an_expired_session_is_refused_and_removed(client):
    c = signed_in(client)
    h = next(iter(fr._memory.sessions))
    fr._memory.sessions[h]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert c.get("/auth/me").status_code == 401 and fr._memory.sessions == {}


def test_a_forged_cookie_is_refused(client):
    client.cookies.set(COOKIE, "forged")
    assert client.get("/auth/me").status_code == 401 and client.get("/fruits/today").status_code == 401


# cross-site requests --------------------------------------------------------------------------


def test_another_site_cannot_act_as_a_signed_in_person(client):
    c = signed_in(client)
    for origin in ("https://evil.example", "null"):
        r = c.put("/me/fruits/bible", json={"ask": "x"}, headers={"Origin": origin})
        assert r.status_code == 403 and "cross-site" in r.json()["detail"], origin
    assert c.get("/me/fruits").json() == []


def test_a_cookie_request_with_no_origin_is_refused_unless_the_browser_says_same_origin(client):
    c = signed_in(client)
    for site, expected in (("cross-site", 403), ("same-site", 403), ("same-origin", 200)):
        req = c.build_request("PUT", "/me/fruits/bible", json={"ask": "x"}, headers={"Sec-Fetch-Site": site})
        req.headers.pop("origin", None)
        assert c.send(req).status_code == expected, site


def test_signing_in_cannot_be_forced_from_another_site(client):
    make(client)
    assert login(browser(), headers={"Origin": "https://evil.example"}).status_code == 403


def test_a_cookie_request_must_be_json(client):
    c = signed_in(client)
    r = c.post("/auth/logout-all", content=b"x=1", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415


def test_reading_is_never_blocked_and_a_bearer_request_has_no_cookie_to_forge(client):
    c = signed_in(client)
    assert c.get("/auth/me", headers={"Origin": "https://evil.example"}).status_code == 200
    body = {"user_id": "kim", "email": "kim@example.com", "password": PW}
    r = client.post("/admin/users", json=body, headers={**OWNER, "Origin": "https://evil.example"})
    assert r.status_code == 200


def test_the_configured_public_origin_is_accepted_too(client, monkeypatch):
    monkeypatch.setattr(main.get_settings(), "public_origin", "https://app.example.com")
    c = signed_in(client)
    assert c.put("/me/fruits/bible", json={}, headers={"Origin": "https://app.example.com"}).status_code == 200


# wrong guesses --------------------------------------------------------------------------------


def test_wrong_password_and_unknown_email_look_the_same(client):
    make(client)
    a = login(browser(), "not the password at all")
    b = login(browser(), "not the password at all", email="nobody@example.com")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_five_wrong_guesses_lock_the_email_even_for_the_right_password(client):
    make(client)
    other = browser()
    for _ in range(5):
        assert login(other, "wrong wrong wrong 1").status_code == 401
    assert login(other).status_code == 429


def test_the_count_is_in_the_database_so_a_restart_does_not_forget_it(client):
    make(client)
    for _ in range(5):
        login(browser(), "wrong wrong wrong 1")
    assert len(fr._memory.failures) >= 5
    assert login(browser()).status_code == 429  # a different client, same account


def test_a_good_sign_in_clears_the_count(client):
    make(client)
    other = browser()
    for _ in range(3):
        login(other, "wrong wrong wrong 1")
    assert login(other).status_code == 200
    for _ in range(4):
        login(other, "wrong wrong wrong 1")
    assert login(other).status_code == 200


def test_many_wrong_emails_from_one_address_do_not_lock_a_real_account(client):
    make(client)
    other = browser()
    for n in range(8):
        login(other, "wrong wrong wrong 1", email=f"nobody{n}@example.com")
    assert login(other).status_code == 200


def test_the_address_comes_from_the_proxy_header_not_the_caller_controlled_one(client):
    make(client)
    other = browser()
    for n in range(20):
        login(other, "wrong wrong wrong 1", email=f"x{n}@example.com",
              headers={"X-Real-IP": "198.51.100.7", "X-Forwarded-For": f"10.0.0.{n}"})
    assert login(other, headers={"X-Real-IP": "198.51.100.7"}).status_code == 429  # however it is dressed up
    assert login(other, headers={"X-Real-IP": "198.51.100.8"}).status_code == 200


def test_wrong_answers_are_slowed_down(client, monkeypatch):
    waits = []

    async def record(seconds):
        waits.append(seconds)

    monkeypatch.setattr(fr, "_sleep", record)
    make(client)
    other = browser()
    for _ in range(4):
        login(other, "wrong wrong wrong 1")
    assert waits == [0.0, 0.5, 1.0, 2.0] and delay_after(1) == 0 and delay_after(9) == 2.0


def test_the_limiter_forgets_after_its_window():
    store = InMemoryFruitStore()
    now = [datetime(2026, 12, 1, tzinfo=timezone.utc)]
    lim = FailureLimiter(store, max_failures=2, clock=lambda: now[0])
    run(lim.fail("k"))
    run(lim.fail("k"))
    assert run(lim.blocked("k"))
    now[0] += timedelta(minutes=16)
    assert not run(lim.blocked("k"))


# who can see what -----------------------------------------------------------------------------


def test_another_account_is_refused_the_owners_issue_and_quiz(client):
    c = signed_in(client)
    issue = demo_issue(main.today())
    main._memory.issues[issue.date] = issue
    for path in ("/issue/today", "/quiz/today", "/tasks/today", "/day", "/issue/speak", "/jarvis/speak"):
        assert c.get(path).status_code == 403, path


def test_the_owner_signs_in_and_reaches_everything(client):
    run(set_credentials(fr._memory, "eli", "eli@example.com", PW, is_admin=True, name="Eli"))
    c = browser()
    assert login(c, email="eli@example.com").json()["is_admin"] is True
    issue = demo_issue(main.today())
    main._memory.issues[issue.date] = issue
    assert c.get("/issue/today").status_code == 200 and c.get("/admin/users").status_code == 200


def test_only_the_owner_can_create_accounts(client):
    c = signed_in(client)
    body = {"user_id": "kim", "email": "kim@example.com", "password": PW}
    assert c.post("/admin/users", json=body).status_code == 403
    assert client.post("/admin/users", json=body).status_code == 401


def test_there_are_no_per_person_tokens(client):
    make(client)
    body = {"user_id": "kim", "email": "kim@example.com", "password": PW}
    assert client.post("/admin/users", json=body, headers=OWNER).json() == {"user_id": "kim"}
    assert "token_hash" not in fr._memory.users["kim"]
    assert client.post("/admin/users/sam/token", headers=OWNER).status_code in (404, 405)
    assert client.get("/me/fruits", headers={"Authorization": "Bearer ff_anything"}).status_code == 401


def test_the_people_list_never_contains_a_hash(client):
    make(client)
    listing = client.get("/admin/users", headers=OWNER).json()
    assert listing and all("password_hash" not in u and "token_hash" not in u for u in listing)


def test_the_owner_link_can_be_switched_off(client, monkeypatch):
    assert client.get("/go/owner-token").status_code == 303
    monkeypatch.setattr(main.get_settings(), "enable_go_link", False)
    assert client.get("/go/owner-token").status_code == 404


# accounts -------------------------------------------------------------------------------------


def test_email_is_unique_and_case_insensitive(client):
    make(client)
    body = {"user_id": "kim", "email": "SAM@example.com", "password": PW}
    r = client.post("/admin/users", json=body, headers=OWNER)
    assert r.status_code == 422 and "already in use" in r.json()["detail"] and "kim" not in fr._memory.users


def test_a_weak_first_password_creates_nothing(client):
    body = {"user_id": "kim", "email": "kim@example.com", "password": "short"}
    assert client.post("/admin/users", json=body, headers=OWNER).status_code == 422
    assert "kim" not in fr._memory.users


def test_changing_the_password_ends_other_sign_ins_keeps_this_one_and_is_logged(client):
    a = signed_in(client)
    b = browser()
    login(b)
    new = "another long phrase 7 ok"
    assert a.post("/auth/password", json={"current": "wrong wrong wrong 1", "new": new}).status_code == 401
    assert a.post("/auth/password", json={"current": PW, "new": "short"}).status_code == 422
    assert a.post("/auth/password", json={"current": PW, "new": new}).status_code == 200
    assert a.get("/auth/me").status_code == 200 and b.get("/auth/me").status_code == 401
    assert login(browser()).status_code == 401 and login(browser(), new).status_code == 200
    assert any(e["action"] == "password_changed" for e in fr._memory.audit if e["user_id"] == "sam")


def test_deleting_a_person_signs_them_out(client):
    c = signed_in(client)
    assert client.delete("/admin/users/sam", headers=OWNER).status_code == 200
    assert c.get("/auth/me").status_code == 401 and login(browser()).status_code == 401


def test_odd_input_is_refused_not_a_server_error(client):
    assert client.get("/go/é").status_code == 404
    assert client.get("/auth/me", headers={"Authorization": "Bearer éé".encode("latin-1")}).status_code == 401
    assert login(browser(), "x", email="not an email").status_code == 401


# reset links ----------------------------------------------------------------------------------


def issue_link(client, user="sam"):
    r = client.post(f"/admin/users/{user}/reset-link", headers=OWNER)
    assert r.status_code == 200, r.text
    link = r.json()["link"]
    assert link.startswith("https://testserver/#reset=")  # the secret is after the #, so no server or log sees it
    return link.split("#reset=")[1]


def test_the_owner_issues_a_one_time_link_and_the_person_chooses_their_own_password(client):
    c = signed_in(client)
    secret = issue_link(client)
    assert hash_token(secret) in fr._memory.resets and secret not in repr(fr._memory.resets)  # a hash only
    fresh = browser()
    r = fresh.post("/auth/reset", json={"secret": secret, "new_password": "a brand new long phrase"})
    assert r.status_code == 200 and COOKIE not in fresh.cookies  # nobody is signed in by it
    assert c.get("/auth/me").status_code == 401  # the older sign-in ended
    assert login(browser()).status_code == 401
    assert login(browser(), "a brand new long phrase").status_code == 200
    kinds = [e["action"] for e in fr._memory.audit if e["user_id"] == "sam"]
    assert "reset_issued" in kinds and "reset_used" in kinds


def test_a_reset_link_works_once(client):
    make(client)
    secret = issue_link(client)
    assert browser().post("/auth/reset", json={"secret": secret, "new_password": "a brand new long phrase"}).status_code == 200
    again = browser().post("/auth/reset", json={"secret": secret, "new_password": "yet another long phrase"})
    assert again.status_code == 422 and "not valid" in again.json()["detail"]


def test_a_reset_link_expires(client):
    make(client)
    secret = issue_link(client)
    fr._memory.resets[hash_token(secret)]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    r = browser().post("/auth/reset", json={"secret": secret, "new_password": "a brand new long phrase"})
    assert r.status_code == 422 and "expired" in r.json()["detail"]


def test_a_rejected_password_does_not_use_up_the_link(client):
    make(client)
    secret = issue_link(client)
    assert browser().post("/auth/reset", json={"secret": secret, "new_password": "short"}).status_code == 422
    assert browser().post("/auth/reset", json={"secret": secret, "new_password": "a brand new long phrase"}).status_code == 200


def test_a_guessed_link_is_refused_and_guessing_is_limited(client):
    make(client)
    other = browser()
    for _ in range(20):
        r = other.post("/auth/reset", json={"secret": "guess", "new_password": "a brand new long phrase"})
        assert r.status_code == 422
    assert other.post("/auth/reset", json={"secret": "guess", "new_password": "a brand new long phrase"}).status_code == 429


def test_only_the_owner_can_issue_a_link_and_only_for_a_real_person(client):
    c = signed_in(client)
    assert c.post("/admin/users/sam/reset-link").status_code == 403
    assert client.post("/admin/users/ghost/reset-link", headers=OWNER).status_code == 404
    assert client.post("/admin/users/sam/reset-link").status_code == 401


# the owner's variables ------------------------------------------------------------------------


def test_the_owner_signs_in_with_the_variables_set_at_startup(monkeypatch):
    s = main.get_settings()
    for k, v in {
        "store": "memory", "api_token": "owner-token", "default_user_id": "eli", "debug": True,
        "owner_email": "Eli@Example.com", "owner_password": PW, "owner_name": "Eli",
    }.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(fr, "_memory", InMemoryFruitStore())
    with TestClient(main.app, headers={"Origin": "http://testserver"}) as c:  # entering runs the app's startup
        r = c.post("/auth/login", json={"email": "eli@example.com", "password": PW})
        assert r.status_code == 200 and r.json()["is_admin"] is True and r.json()["name"] == "Eli"


def test_bootstrap_changes_nothing_when_current_and_updates_when_a_variable_changes():
    store = InMemoryFruitStore()
    assert run(bootstrap_owner(store, "eli", "eli@example.com", PW)) == "owner sign-in set from the variables"
    run(store.put_session("h", {"user_id": "eli", "expires_at": datetime.now(timezone.utc) + timedelta(days=1)}))
    assert run(bootstrap_owner(store, "eli", "eli@example.com", PW)) == "owner sign-in already up to date"
    assert "h" in store.sessions  # a restart does not sign the owner out
    assert run(bootstrap_owner(store, "eli", "eli@example.com", "a different long phrase 4")).endswith("variables")
    assert store.sessions == {}  # a changed password does


def test_bad_owner_variables_are_reported_and_never_stop_the_app():
    store = InMemoryFruitStore()
    assert run(bootstrap_owner(store, "eli", "", "")) == "owner sign-in not configured"
    assert "needs both" in run(bootstrap_owner(store, "eli", "eli@example.com", ""))
    assert "OWNER_EMAIL not used" in run(bootstrap_owner(store, "eli", "not-an-email", PW))
    msg = run(bootstrap_owner(store, "eli", "eli@example.com", "short"))
    assert "OWNER_PASSWORD not used" in msg and "short" not in msg and store.users == {}


def test_two_accounts_cannot_share_the_owners_email():
    store = InMemoryFruitStore()
    run(set_credentials(store, "sam", "eli@example.com", PW))
    assert "already in use" in run(bootstrap_owner(store, "eli", "eli@example.com", PW))
    with pytest.raises(UserError):
        run(set_credentials(store, "kim", "ELI@example.com", PW))
