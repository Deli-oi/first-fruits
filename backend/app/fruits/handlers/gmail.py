"""Gmail fruit: the newest inbox subjects over IMAP with an app password. Read-only.

Only sender and subject are read, never message bodies, and nothing is sent or changed.
Used for the first small group of users; see reports/Multi user connector app risks.md for why
full Gmail API access waits.
"""

from ...sources.gmail_imap import recent_mail
from ..connections import ConnectionVault
from ..runner import FruitOutput
from ..schema import FruitManifest

LIMIT = 8


class GmailImapHandler:
    def __init__(self, vault: ConnectionVault | None, imap_cls=None):
        self._vault, self._imap_cls = vault, imap_cls

    async def preflight(self, manifest: FruitManifest) -> str | None:
        if self._vault is None:
            return "credential vault is not configured"
        return None if manifest.auth.secret_ref else "no connection set for this fruit"

    async def run(self, manifest: FruitManifest) -> FruitOutput:
        secret = await self._vault.load(
            manifest.user_id, manifest.auth.secret_ref, reason="morning briefing: inbox subjects"
        )
        kwargs = {"imap_cls": self._imap_cls} if self._imap_cls else {}
        items = await recent_mail(secret["user"], secret["app_password"], LIMIT, **kwargs)
        text = "\n".join(f"{m.sender}: {m.subject}" for m in items) or "Inbox is empty."
        return FruitOutput(text=text, data={"count": len(items)})
