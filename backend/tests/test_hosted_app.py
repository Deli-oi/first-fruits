"""The backend serves the app, so one link sets up any window.

Typing a server address and pasting a token into every browser and Home Screen install was
the thing he actually found annoying, and separate storage per window made it recur.
"""

from fastapi.testclient import TestClient

from app import main
from app.store import InMemoryStore

TOKEN = "testtok"


def _client(store):
    """https, because the cookie is Secure wherever the request is."""
    main.app.dependency_overrides[main.get_store] = lambda: store
    return TestClient(main.app, base_url="https://testserver")


def test_the_page_is_served_and_is_the_hosted_build(monkeypatch):
    monkeypatch.setattr(main.get_settings(), "api_token", TOKEN)
    try:
        r = _client(InMemoryStore()).get("/")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/html")
        # the flag that tells the page to use relative paths and the cookie
        assert '"same_origin": true' in r.text or '"same_origin":true' in r.text
    finally:
        main.app.dependency_overrides.clear()


def test_the_link_signs_the_window_in(monkeypatch):
    monkeypatch.setattr(main.get_settings(), "api_token", TOKEN)
    try:
        c = _client(InMemoryStore())
        r = c.get(f"/go/{TOKEN}", follow_redirects=False)
        assert r.status_code == 303
        assert r.headers["location"] == "/"
        cookie = r.headers["set-cookie"]
        assert "HttpOnly" in cookie and "Secure" in cookie and "max-age=31536000" in cookie.lower()

        # over plain http the Secure flag is dropped, or local development breaks invisibly
        plain = TestClient(main.app, base_url="http://testserver")
        assert "Secure" not in plain.get(f"/go/{TOKEN}", follow_redirects=False).headers["set-cookie"]

        # and from then on the API answers that window with no Authorization header at all
        assert c.get("/tasks/today").status_code == 200
    finally:
        main.app.dependency_overrides.clear()


def test_a_wrong_link_is_a_404_not_a_hint(monkeypatch):
    monkeypatch.setattr(main.get_settings(), "api_token", TOKEN)
    try:
        c = _client(InMemoryStore())
        r = c.get("/go/not-the-token", follow_redirects=False)
        assert r.status_code == 404
        assert "token" not in r.text.lower()  # says nothing about what was wrong
        assert c.get("/tasks/today").status_code == 401
    finally:
        main.app.dependency_overrides.clear()


def test_the_bearer_token_still_works_for_the_pages_copy(monkeypatch):
    monkeypatch.setattr(main.get_settings(), "api_token", TOKEN)
    try:
        c = _client(InMemoryStore())
        assert c.get("/tasks/today", headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 200
        assert c.get("/tasks/today", headers={"Authorization": "Bearer wrong"}).status_code == 401
    finally:
        main.app.dependency_overrides.clear()
