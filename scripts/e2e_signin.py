"""End-to-end check of signing in on the copy the backend serves at its own origin.

    cd backend && STORE=memory DEBUG=true API_TOKEN=testtok TOKEN_ENC_KEY=<fernet key> \
        python -m uvicorn app.main:app --port 8765
    curl -XPOST -H 'Authorization: Bearer testtok' localhost:8765/dev/seed
    python scripts/e2e_signin.py

Checks that a window with no sign-in sees only a sign-in form, that a wrong password is refused, that a
second person signs in and sees only the Fruits screen (never the owner's issue), that signing out
works, and that the owner can sign in with a password and still reaches the issue.
"""

import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = os.environ.get("BASE", "http://localhost:8765")
ADMIN = {"Authorization": "Bearer testtok"}
PW = "a long passphrase 9"
fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" - " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


async def text(pg):
    return await pg.inner_text("#app")


async def sign_in(pg, email, password):
    await pg.fill("#li-email", email)
    await pg.fill("#li-pw", password)
    await pg.get_by_role("button", name="Sign in").click()
    await pg.wait_for_timeout(1800)


async def main():
    async with async_playwright() as p:
        opts = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME_PATH"):
            opts["executable_path"] = os.environ["CHROME_PATH"]
        b = await p.chromium.launch(**opts)

        # set up two accounts through the admin routes, using a separate request context
        api = await p.request.new_context(base_url=BASE, extra_http_headers=ADMIN)
        await api.post("/dev/seed")
        await api.delete("/admin/users/sam")  # repeatable against the same server
        r = await api.post("/admin/users", data={"user_id": "sam", "name": "Sam", "email": "sam@example.com", "password": PW})
        check("the owner can create a person with a password", r.ok, await r.text())
        r = await api.post("/admin/owner", data={"email": "eli@example.com", "password": PW, "name": "Eli"})
        check("the owner can set their own password", r.ok, await r.text())

        # a window with no sign-in
        ctx = await b.new_context(viewport={"width": 430, "height": 932})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(BASE + "/")
        await pg.wait_for_timeout(1800)
        t = await text(pg)
        check("an unknown window sees a sign-in form", "Sign in" in t and await pg.locator("#li-pw").count() == 1, t[:200])
        check("it shows none of the owner's data", "Antikythera" not in t and "Morning Issue" not in t)
        check("the password field hides what is typed", await pg.get_attribute("#li-pw", "type") == "password")

        await sign_in(pg, "sam@example.com", "the wrong password 1")
        check("a wrong password is refused with a plain message", "do not match" in await text(pg), (await text(pg))[:200])

        # Sam
        await sign_in(pg, "sam@example.com", PW)
        t = await text(pg)
        check("Sam lands on his own Fruits screen", "Fruits" in t and "The sources that shape your day" in t, t[:200])
        check("Sam never sees the owner's issue", "Antikythera" not in t and "Morning Issue" not in t and "Recall" not in t)
        await pg.screenshot(path=os.environ.get("SHOT", "signin.png"), full_page=True)
        owner_routes = []
        for path in ("/issue/today", "/quiz/today", "/day", "/tasks/today"):
            resp = await ctx.request.get(BASE + path)
            owner_routes.append((path, resp.status))
        check("the owner's data is refused to Sam", all(s == 403 for _p, s in owner_routes), str(owner_routes))

        await pg.evaluate("go('settings')")
        await pg.wait_for_timeout(300)
        t = await text(pg)
        check("Sam's account page offers sign out and a password change", "Sign out" in t and "Change password" in t, t[:300])
        await pg.get_by_role("button", name="Sign out").click()
        await pg.wait_for_timeout(1500)
        check("signing out returns to the form", await pg.locator("#li-pw").count() == 1, (await text(pg))[:200])
        check("and the data stays closed", (await ctx.request.get(BASE + "/fruits/today")).status == 401)

        # the owner, by password, reaches the issue
        await sign_in(pg, "eli@example.com", PW)
        t = await text(pg)
        check("the owner signs in and reaches the home screen", "Morning Issue" in t, t[:200])
        check("the owner's data loads", "Live" in t and "Not showing live data" not in t, t[:200])
        await pg.evaluate("go('settings')")
        await pg.wait_for_timeout(300)
        check("the owner can sign out too", "Sign out" in await text(pg))

        small = await pg.evaluate(
            "[...document.querySelectorAll('#app button, #app input')]"
            ".filter(e=>e.getBoundingClientRect().height<44&&e.offsetParent!==null).map(e=>e.id||e.textContent.slice(0,20))"
        )
        check("controls are at least 44px tall", not small, ", ".join(small))
        check("no script errors", not errs, "; ".join(errs[:2]))
        await b.close()
    print("\n" + ("all passed" if not fails else f"{len(fails)} failed: " + ", ".join(fails)))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))
