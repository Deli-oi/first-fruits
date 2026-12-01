"""End-to-end check of the Fruits screen in the copy the backend serves at its own origin.

    cd backend && STORE=memory DEBUG=true API_TOKEN=testtok TOKEN_ENC_KEY=<fernet key> \
        python -m uvicorn app.main:app --port 8765
    curl -XPOST -H 'Authorization: Bearer testtok' localhost:8765/dev/seed
    python scripts/e2e_fruits.py

Uses Playwright's own Chromium unless CHROME_PATH names a browser. The seeded briefing is labelled
DEMO DATA in its text, and this script checks that label is what is on screen.
"""

import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = os.environ.get("BASE", "http://localhost:8765")
fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" - " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


async def text(pg):
    return await pg.inner_text("#app")


async def main():
    async with async_playwright() as p:
        opts = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME_PATH"):
            opts["executable_path"] = os.environ["CHROME_PATH"]
        b = await p.chromium.launch(**opts)
        pg = await b.new_page(viewport={"width": 430, "height": 932})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        await pg.goto(BASE + "/go/testtok")
        await pg.wait_for_timeout(2500)
        check("signed in through the link", "First Fruits" in await text(pg))

        # start from a clean list so the run can be repeated against the same server
        for kind in ("bible", "google-calendar", "ics-calendar", "gmail-imap"):
            await pg.request.delete(f"{BASE}/me/fruits/{kind}", headers={"Origin": BASE})
        await pg.goto(BASE + "/")
        await pg.wait_for_timeout(1500)
        await pg.get_by_role("button", name="Fruits").first.click()
        await pg.wait_for_timeout(1200)
        t = await text(pg)
        check("opens the Fruits screen", "The sources that shape your day" in t, t[:160])
        check("shows the seeded briefing labelled as demo", "DEMO DATA" in t and "Come after me." in t, t[:300])
        check("shows what was skipped", "Skipped this morning" in t, t[:300])
        check("marks AI-written text", "AI-written" in t)
        check("lists the catalog", "Daily Mass readings" in t and "Google Calendar" in t, t[:400])

        # add a fruit, change its ask, remove it
        await pg.get_by_role("button", name="Add Daily Mass readings").click()
        await pg.wait_for_timeout(900)
        check("adding a fruit works", await pg.locator("#fa-bible").count() == 1)
        await pg.fill("#fa-bible", "Only the Gospel, one line.")
        card = pg.locator("div.note", has=pg.locator("#fa-bible"))
        await card.get_by_role("button", name="Save", exact=True).click()
        await pg.wait_for_timeout(900)
        check("saving the ask is kept", await pg.input_value("#fa-bible") == "Only the Gospel, one line.")
        check("says it saved", "Saved." in await text(pg))

        # a fruit that needs a connection offers the way to make one, and a bad link is refused
        await pg.get_by_role("button", name="Add Calendar link").click()
        await pg.wait_for_timeout(900)
        await pg.fill("#fc-ics", "http://127.0.0.1/secret.ics")
        await pg.get_by_role("button", name="Save link").click()
        await pg.wait_for_timeout(900)
        check("a private calendar link is refused", "check what you entered" in await text(pg), (await text(pg))[:300])

        await pg.get_by_role("button", name="Remove Daily Mass readings").click()
        await pg.wait_for_timeout(900)
        check("removing a fruit works", await pg.locator("#fa-bible").count() == 0)

        # the controls meet the house rules: a name and at least 44px
        small = await pg.evaluate(
            "[...document.querySelectorAll('#app button, #app input, #app textarea')]"
            ".filter(e=>e.getBoundingClientRect().height<44&&e.offsetParent!==null)"
            ".map(e=>(e.id||e.textContent||e.tagName).slice(0,30))"
        )
        check("every control is at least 44px tall", not small, ", ".join(small))
        unnamed = await pg.evaluate(
            "[...document.querySelectorAll('#app button, #app input, #app textarea')]"
            ".filter(e=>!(e.getAttribute('aria-label')||e.textContent.trim()||e.labels&&e.labels.length))"
            ".map(e=>e.id||e.tagName)"
        )
        check("every control has an accessible name", not unnamed, ", ".join(unnamed))

        await pg.screenshot(path=os.environ.get("SHOT", "fruits.png"), full_page=True)
        check("no script errors", not errs, "; ".join(errs[:2]))
        await b.close()
    print("\n" + ("all passed" if not fails else f"{len(fails)} failed: " + ", ".join(fails)))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))
