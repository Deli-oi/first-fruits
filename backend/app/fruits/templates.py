"""The fruits a person can add from a list. Each is a ready-made manifest they can personalize.

A user picks a template and may change only the ask (and whether it is on). Everything that
decides what the fruit can do (handler, mode, tools) comes from here, never from the request.
"""

from .schema import FruitManifest

TEMPLATES: dict[str, dict] = {
    "bible": {
        "title": "Daily Mass readings",
        "description": "Today's Mass readings from the USCCB feed, with a short note on applying them.",
        "needs": "nothing to connect",
        "tools": [{"name": "fetch_readings", "description": "Fetch today's readings.", "read_only": True}],
        "ask": "Show the readings as written. Then add a two or three sentence note on how to apply the "
        "Gospel to today. Label the note as AI-written.",
        "auth": {"type": "none"},
    },
    "google-calendar": {
        "title": "Google Calendar",
        "description": "Today's events from your Google Calendar. Read-only.",
        "needs": "sign in with Google",
        "tools": [{"name": "list_events", "description": "List today's events.", "read_only": True}],
        "ask": "Three bullets at most: time, title, and anything I should prepare for.",
        "auth": {"type": "oauth2", "secret_ref": "conn_gcal", "scopes": ["calendar.readonly"]},
    },
    "ics-calendar": {
        "title": "Calendar link",
        "description": "Today's events from a private calendar link. Read-only.",
        "needs": "a private calendar address",
        "tools": [{"name": "list_events", "description": "List today's events.", "read_only": True}],
        "ask": "Three bullets at most: time, title, and anything I should prepare for.",
        "auth": {"type": "api_key", "secret_ref": "conn_ics"},
    },
    "gmail-imap": {
        "title": "Email subjects",
        "description": "The newest email senders and subjects. Never reads message bodies.",
        "needs": "an app password",
        "tools": [{"name": "recent_subjects", "description": "Newest subjects.", "read_only": True}],
        "ask": "Pick the three that most need a reply and say why in a few words.",
        "auth": {"type": "api_key", "secret_ref": "conn_gmail"},
    },
}


class UnknownTemplate(KeyError):
    pass


def catalog() -> list[dict]:
    return [
        {"kind": k, "title": t["title"], "description": t["description"], "needs": t["needs"], "ask": t["ask"]}
        for k, t in TEMPLATES.items()
    ]


def instantiate(kind: str, user_id: str, ask: str | None = None, enabled: bool = True) -> FruitManifest:
    t = TEMPLATES.get(kind)
    if t is None:
        raise UnknownTemplate(kind)
    return FruitManifest(
        name=kind, handler=kind, description=t["description"], user_id=user_id, mode="read",
        enabled=enabled, auth=t["auth"], tools=t["tools"], ask=t["ask"] if ask is None else ask,
    )
