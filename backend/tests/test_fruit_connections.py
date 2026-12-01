"""Per-user envelope encryption, the access log, and deleting a user."""

import asyncio
import json

import pytest
from cryptography.fernet import Fernet

from app.fruits.connections import ConnectionError_, ConnectionVault
from app.fruits.store import InMemoryFruitStore


def run(coro):
    return asyncio.run(coro)


def make():
    store = InMemoryFruitStore()
    return ConnectionVault(Fernet.generate_key().decode(), store), store


SECRET = {"refresh_token": "1//super-secret-refresh-token"}


def test_save_then_load_round_trips():
    vault, _ = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    assert run(vault.load("eli", "conn_gcal", reason="morning run")) == SECRET


def test_the_database_never_holds_plaintext():
    vault, store = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    dump = json.dumps({"keys": store.keys, "secrets": {f"{u}/{r}": b for (u, r), b in store.secrets.items()},
                       "audit": store.audit})
    assert "super-secret" not in dump and "refresh_token" not in dump


def test_users_get_different_keys_and_cannot_read_each_other():
    vault, store = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    run(vault.save("sam", "conn_gcal", {"refresh_token": "sam-token"}))
    assert store.keys["eli"] != store.keys["sam"]
    # Move Sam's ciphertext under Eli's name: Eli's key must not open it.
    store.secrets[("eli", "conn_gcal")] = store.secrets[("sam", "conn_gcal")]
    with pytest.raises(ConnectionError_, match="cannot be opened"):
        run(vault.load("eli", "conn_gcal", reason="attack"))


def test_missing_credential_is_an_error_not_an_empty_value():
    vault, _ = make()
    with pytest.raises(ConnectionError_, match="not connected"):
        run(vault.load("eli", "conn_gcal", reason="x"))


def test_wrong_master_key_cannot_open_anything():
    vault, store = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    other = ConnectionVault(Fernet.generate_key().decode(), store)
    with pytest.raises(ConnectionError_):
        run(other.load("eli", "conn_gcal", reason="x"))


def test_bad_master_keys_are_refused():
    store = InMemoryFruitStore()
    with pytest.raises(ConnectionError_, match="not set"):
        ConnectionVault("", store)
    with pytest.raises(ConnectionError_, match="not a valid"):
        ConnectionVault("not-a-fernet-key", store)


def test_audit_log_records_every_use_and_never_a_secret():
    vault, store = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    run(vault.load("eli", "conn_gcal", reason="05:40 briefing"))
    run(vault.revoke("eli", "conn_gcal"))
    log = run(store.list_audit("eli"))
    assert [e["action"] for e in reversed(log)] == ["save", "read", "delete"]
    assert any(e["reason"] == "05:40 briefing" for e in log)
    assert "super-secret" not in json.dumps(log)
    assert run(store.list_audit("sam")) == []


def test_revoke_removes_the_secret():
    vault, _ = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    run(vault.revoke("eli", "conn_gcal"))
    with pytest.raises(ConnectionError_):
        run(vault.load("eli", "conn_gcal", reason="x"))


def test_deleting_a_user_makes_a_leaked_backup_unreadable():
    vault, store = make()
    run(vault.save("eli", "conn_gcal", SECRET))
    run(vault.save("eli", "conn_gmail", {"app_password": "pw"}))
    backup = dict(store.secrets)  # a copy of the ciphertext, as a database backup would hold
    run(vault.delete_user("eli"))
    assert run(store.list_secret_refs("eli")) == [] and "eli" not in store.keys
    store.secrets.update(backup)  # restore the old ciphertext
    with pytest.raises(ConnectionError_, match="no credentials"):
        run(vault.load("eli", "conn_gcal", reason="restore attempt"))
