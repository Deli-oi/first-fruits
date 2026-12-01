"""Email and password sign-in: sessions, rate limiting, who can see what, and what is stored."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import main
from app.fruits import passwords
from app.fruits import routes as fr
from app.fruits.ratelimit import FailureLimiter
from app.fruits.store import InMemoryFruitStore
from app.seed import demo_issue

ADMIN = {"Authorization": "Bearer owner-token"}
PW = "a long passphrase 9"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def client(monkeypatch):
    s = main.get_settings()
    for k, v in {
        "store": "memory", "api_token": "owner-token", "default_user_id": "eli",
        "token_enc_key": Fernet.generate_key().decode(), "session_days": 30,
    }.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(fr, "_memory", InMemoryFruitStore())
    monkeypatch.setattr(fr, "_limiter", FailureLimiter(max_failures=5, limits={"ip": 20}))
    return TestClient(main.app, follow_redirects=False)


def signed_in(client, email="sam@example.com", user_id="sam", password=PW):
    r = client.post("/admin/users", json={"user_id": user_id, "name": "Sam", "email": email, "password": password}, headers=ADMIN)
    assert r.status_code == 200, r.text
    c = TestClient(main.app, follow_redirects=False)
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return c


# passwords ------------------------------------------------------------------------------------


def test_hashing_is_salted_and_verifies():
    a, b = passwords.hash_password(PW), passwords.hash_password(PW)
    assert a != b and a.startswith("scrypt$") and PW not in a
    assert passwords.verify_password(PW, a) and not passwords.verify_password("wrong password!", a)
    assert not passwords.verify_password(PW, "garbage") and not passwords.verify_password(PW, "md5$1$2$3$4$5")


@pytest.mark.parametrize("bad", ["short", "aaaaaaaaaaaa", "x" * 300])
def test_weak_passwords_are_refused(bad):
    with pytest.raises(passwords.WeakPassword):
        passwords.check_strength(bad)


# sign in and out ------------------------------------------------------------------------------


def test_sign_in_sets_a_locked_down_cookie_and_opens_the_account(client):
    c = signed_in(client)
    me = c.get("/auth/me").json()
    assert me["user_id"] == "sam" and me["is_admin"] is False and me["email"] == "sam@example.com"
    r = TestClient(main.app).post("/auth/login", json={"email": "SAM@Example.com ", "password": PW})
    cookie = r.headers["set-cookie"].lower()
    assert r.status_code == 200 and "httponly" in cookie and "samesite=lax" in cookie and "ff_session=" in cookie


def test_the_cookie_is_secure_behind_https(client):
    signed_in(client)
    r = TestClient(main.app).post(
        "/auth/login", json={"email": "sam@example.com", "password": PW}, headers={"x-forwarded-proto": "https"}
    )
    assert "secure" in r.headers["set-cookie"].lower()


def test_wrong_password_and_unknown_email_look_the_same(client):
    signed_in(client)
    a = TestClient(main.app).post("/auth/login", json={"email": "sam@example.com", "password": "not the password"})
    b = TestClient(main.app).post("/auth/login", json={"email": "nobody@example.com", "password": "not the password"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_not_signed_in_is_401_and_a_bogus_cookie_is_too(client):
    assert client.get("/auth/me").status_code == 401
    client.cookies.set("ff_session", "forged")
    assert client.get("/auth/me").status_code == 401
    assert client.get("/fruits/today").status_code == 401


def test_sign_out_ends_the_session_even_if_the_cookie_is_replayed(client):
    c = signed_in(client)
    token = c.cookies.get("ff_session")
    assert c.post("/auth/logout").json() == {"ok": True}
    replay = TestClient(main.app)
    replay.cookies.set("ff_session", token)
    assert replay.get("/auth/me").status_code == 401


def test_an_expired_session_is_refused_and_removed(client):
    c = signed_in(client)
    h = next(iter(fr._memory.sessions))
    fr._memory.sessions[h]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert c.get("/auth/me").status_code == 401
    assert fr._memory.sessions == {}


def test_only_a_hash_of_the_session_and_password_is_stored(client):
    c = signed_in(client)
    blob = repr(fr._memory.sessions) + repr(fr._memory.users)
    assert c.cookies.get("ff_session") not in blob and PW not in blob


# too many guesses -----------------------------------------------------------------------------


def test_five_wrong_guesses_lock_the_email_even_for_the_right_password(client):
    signed_in(client)
    other = TestClient(main.app)
    for _ in range(5):
        assert other.post("/auth/login", json={"email": "sam@example.com", "password": "wrong wrong 1"}).status_code == 401
    r = other.post("/auth/login", json={"email": "sam@example.com", "password": PW})
    assert r.status_code == 429


def test_a_good_sign_in_clears_the_count(client):
    signed_in(client)
    other = TestClient(main.app)
    for _ in range(3):
        other.post("/auth/login", json={"email": "sam@example.com", "password": "wrong wrong 1"})
    assert other.post("/auth/login", json={"email": "sam@example.com", "password": PW}).status_code == 200
    for _ in range(4):
        other.post("/auth/login", json={"email": "sam@example.com", "password": "wrong wrong 1"})
    assert other.post("/auth/login", json={"email": "sam@example.com", "password": PW}).status_code == 200


def test_the_limiter_forgets_after_its_window():
    now = [0.0]
    lim = FailureLimiter(max_failures=2, window=100, clock=lambda: now[0])
    lim.fail("k")
    lim.fail("k")
    assert lim.blocked("k")
    now[0] = 101
    assert not lim.blocked("k")


# who can see what -----------------------------------------------------------------------------


def test_another_account_is_refused_the_owners_issue_and_quiz(client):
    c = signed_in(client)
    issue = demo_issue(main.today())
    main._memory.issues[issue.date] = issue
    for path in ("/issue/today", "/quiz/today", "/tasks/today", "/day", "/issue/speak", "/jarvis/speak"):
        assert c.get(path).status_code == 403, path


def test_the_owner_signs_in_and_reaches_everything(client):
    r = client.post("/admin/owner", json={"email": "eli@example.com", "password": PW, "name": "Eli"}, headers=ADMIN)
    assert r.json() == {"ok": True, "user_id": "eli"}
    c = TestClient(main.app)
    assert c.post("/auth/login", json={"email": "eli@example.com", "password": PW}).json()["is_admin"] is True
    issue = demo_issue(main.today())
    main._memory.issues[issue.date] = issue
    assert c.get("/issue/today").status_code == 200
    assert c.get("/admin/users").status_code == 200
    assert c.get("/auth/me").json()["is_admin"] is True


def test_only_the_owner_can_set_the_owner_login_or_create_accounts(client):
    c = signed_in(client)
    assert c.post("/admin/owner", json={"email": "x@example.com", "password": PW}).status_code == 403
    assert c.post("/admin/users", json={"user_id": "kim"}).status_code == 403
    assert client.post("/admin/owner", json={"email": "x@example.com", "password": PW}).status_code == 401


def test_two_signed_in_people_see_only_their_own_fruits(client):
    sam = signed_in(client, "sam@example.com", "sam")
    kim = signed_in(client, "kim@example.com", "kim")
    sam.put("/me/fruits/bible", json={"ask": "Sam's ask"})
    assert [m["ask"] for m in sam.get("/me/fruits").json()] == ["Sam's ask"]
    assert kim.get("/me/fruits").json() == []
    sam.post("/me/connect/gmail", json={"user": "sam@example.com", "app_password": "abcdefgh"})
    assert kim.get("/me/connections").json() == [] and sam.get("/me/connections").json() == ["conn_gmail"]


# accounts -------------------------------------------------------------------------------------


def test_email_is_unique_and_case_insensitive(client):
    signed_in(client)
    r = client.post("/admin/users", json={"user_id": "kim", "email": "SAM@example.com", "password": PW}, headers=ADMIN)
    assert r.status_code == 422 and "already in use" in r.json()["detail"]
    assert "kim" not in fr._memory.users  # no half-made account


def test_an_email_needs_a_password_and_the_reverse(client):
    r = client.post("/admin/users", json={"user_id": "kim", "email": "kim@example.com"}, headers=ADMIN)
    assert r.status_code == 422
    r = client.post("/admin/users", json={"user_id": "kim", "email": "kim@example.com", "password": "short"}, headers=ADMIN)
    assert r.status_code == 422 and "kim" not in fr._memory.users


def test_changing_the_password_ends_other_sign_ins_and_keeps_this_one(client):
    a = signed_in(client)
    b = TestClient(main.app)
    b.post("/auth/login", json={"email": "sam@example.com", "password": PW})
    assert a.post("/auth/password", json={"current": "wrong wrong 1", "new": "another long phrase 7"}).status_code == 401
    assert a.post("/auth/password", json={"current": PW, "new": "short"}).status_code == 422
    assert a.post("/auth/password", json={"current": PW, "new": "another long phrase 7"}).status_code == 200
    assert a.get("/auth/me").status_code == 200  # this window stays signed in
    assert b.get("/auth/me").status_code == 401  # the other one is signed out
    assert TestClient(main.app).post("/auth/login", json={"email": "sam@example.com", "password": PW}).status_code == 401
    ok = TestClient(main.app).post("/auth/login", json={"email": "sam@example.com", "password": "another long phrase 7"})
    assert ok.status_code == 200


def test_deleting_a_person_signs_them_out(client):
    c = signed_in(client)
    assert client.delete("/admin/users/sam", headers=ADMIN).status_code == 200
    assert c.get("/auth/me").status_code == 401
    assert TestClient(main.app).post("/auth/login", json={"email": "sam@example.com", "password": PW}).status_code == 401


def test_odd_input_is_refused_not_a_server_error(client):
    assert client.get("/go/é").status_code == 404
    assert client.get("/auth/me", headers={"Authorization": "Bearer éé".encode("latin-1")}).status_code == 401
    r = client.post("/auth/login", json={"email": "not an email", "password": "x"})
    assert r.status_code == 401


def test_one_address_is_allowed_more_tries_than_one_account():
    lim = FailureLimiter(max_failures=5, limits={"ip": 20})
    for _ in range(19):
        lim.fail("ip:1.2.3.4")
    assert not lim.blocked("ip:1.2.3.4")
    lim.fail("ip:1.2.3.4")
    assert lim.blocked("ip:1.2.3.4")
    for _ in range(5):
        lim.fail("email:a@b.co")
    assert lim.blocked("email:a@b.co")


def test_many_wrong_emails_from_one_address_do_not_lock_a_real_account(client):
    signed_in(client)
    other = TestClient(main.app)
    for n in range(8):  # different accounts, one address: below the address ceiling
        other.post("/auth/login", json={"email": f"nobody{n}@example.com", "password": "wrong wrong 1"})
    assert other.post("/auth/login", json={"email": "sam@example.com", "password": PW}).status_code == 200


# the owner's sign-in comes from Railway variables ----------------------------------------------


def test_the_owner_signs_in_with_the_variables_set_at_startup(monkeypatch):
    s = main.get_settings()
    for k, v in {
        "store": "memory", "api_token": "owner-token", "default_user_id": "eli", "debug": True,
        "owner_email": "Eli@Example.com", "owner_password": PW, "owner_name": "Eli",
    }.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(fr, "_memory", InMemoryFruitStore())
    monkeypatch.setattr(fr, "_limiter", FailureLimiter(max_failures=5, limits={"ip": 20}))
    with TestClient(main.app) as c:  # entering the client runs the app's startup
        r = c.post("/auth/login", json={"email": "eli@example.com", "password": PW})
        assert r.status_code == 200 and r.json()["is_admin"] is True and r.json()["name"] == "Eli"


def test_bootstrap_changes_nothing_when_already_current_and_updates_when_a_variable_changes():
    from app.fruits.users import bootstrap_owner

    store = InMemoryFruitStore()
    assert run(bootstrap_owner(store, "eli", "eli@example.com", PW)) == "owner sign-in set from the variables"
    run(store.put_session("h", {"user_id": "eli", "expires_at": datetime.now(timezone.utc) + timedelta(days=1)}))
    assert run(bootstrap_owner(store, "eli", "eli@example.com", PW)) == "owner sign-in already up to date"
    assert "h" in store.sessions  # a restart does not sign the owner out
    assert run(bootstrap_owner(store, "eli", "eli@example.com", "a different long phrase 4")).endswith("variables")
    assert store.sessions == {}  # a changed password does
    assert run(authenticate_for(store, "eli@example.com", "a different long phrase 4")) is not None
    assert run(authenticate_for(store, "eli@example.com", PW)) is None


def authenticate_for(store, email, password):
    from app.fruits.users import authenticate

    return authenticate(store, email, password)


def test_bad_owner_variables_are_reported_and_never_stop_the_app():
    from app.fruits.users import bootstrap_owner

    store = InMemoryFruitStore()
    assert run(bootstrap_owner(store, "eli", "", "")) == "owner sign-in not configured"
    assert "needs both" in run(bootstrap_owner(store, "eli", "eli@example.com", ""))
    assert "OWNER_EMAIL not used" in run(bootstrap_owner(store, "eli", "not-an-email", PW))
    msg = run(bootstrap_owner(store, "eli", "eli@example.com", "short"))
    assert "OWNER_PASSWORD not used" in msg and "short" not in msg
    assert store.users == {}


def test_two_accounts_cannot_share_the_owners_email():
    from app.fruits.users import bootstrap_owner, set_credentials

    store = InMemoryFruitStore()
    run(set_credentials(store, "sam", "eli@example.com", PW))
    assert "already in use" in run(bootstrap_owner(store, "eli", "eli@example.com", PW))
