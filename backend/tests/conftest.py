"""Test-wide setup.

The breached-password lookup is a network call, so it is switched off for every test unless the test
turns it on itself (see test_signin_hardening.py).
"""

import pytest


@pytest.fixture(autouse=True)
def no_breach_lookup(monkeypatch):
    async def none(password, client=None):
        return 0

    monkeypatch.setattr("app.fruits.breach.pwned_count", none)
