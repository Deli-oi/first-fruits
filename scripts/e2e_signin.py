"""End-to-end check of signing in on the copy the backend serves at its own origin.

    cd backend && STORE=memory DEBUG=true API_TOKEN=testtok TOKEN_ENC_KEY=<fernet key> \
        OWNER_EMAIL=eli@example.com OWNER_PASSWORD="a long passphrase 9" \
        python -m uvicorn app.main:app --port 8765
    curl -XPOST -H 'Authorization: Bearer testtok' localhost:8765/dev/seed
    python scripts/e2e_signin.py

The owner signs in from the OWNER_* variables, adds a person on the People screen, makes a reset link, and
the person chooses their own password with it and signs in. A window with no sign-in sees only a form, a
second person never sees the owner's issue, and signing out works.
"""

import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = os.environ.get("BASE", "http://localhost:8765")
ADMIN = {"Authorization": "Bearer testtok"}
PW = "a long passphrase 9"
SAM_FIRST = "first long passphrase 1"
SAM_OWN = "sams own long passphrase 2"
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
        api = await p.request.new_context(base_url=BASE, extra_http_headers=ADMIN)
        await api.post("/dev/seed")
        await api.delete("/admin/users/sam")  # repeatable against the same server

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
        await pg.get_by_role("button", name="Show or hide the password").click()
        check("a Show button reveals it", await pg.get_attribute("#li-pw", "type") == "text")
        await pg.get_by_role("button", name="Show or hide the password").click()

        await sign_in(pg, "eli@example.com", "the wrong password 1")
        check("a wrong password is refused with a plain message", "do not match" in await text(pg), (await text(pg))[:200])

        # the owner, from the OWNER_* variables
        await sign_in(pg, "eli@example.com", PW)
        t = await text(pg)
        check("the owner signs in and reaches the home screen", "Morning Issue" in t, t[:200])
        check("the owner's data loads", "Live" in t and "Not showing live data" not in t, t[:200])

        # People: add Sam, make a reset link
        await pg.evaluate("go('settings')")
        await pg.wait_for_timeout(300)
        await pg.get_by_role("button", name="People").click()
        await pg.wait_for_timeout(800)
        await pg.fill("#pp-name", "Sam")
        await pg.fill("#pp-email", "sam@example.com")
        await pg.fill("#pp-pw", SAM_FIRST)
        await pg.get_by_role("button", name="Add person").click()
        await pg.wait_for_timeout(1200)
        t = await text(pg)
        check("the owner adds a person", "Added Sam" in t and "sam@example.com" in t, t[:300])
        await pg.get_by_role("button", name="Make a reset link for Sam").click()
        await pg.wait_for_timeout(800)
        link = await pg.input_value("#pp-link")
        check("a one-time reset link is shown, secret after the #", "/#reset=" in link, link)

        # Sam opens the link in his own window and chooses his own password
        sctx = await b.new_context(viewport={"width": 430, "height": 932})
        sp = await sctx.new_page()
        serrs = []
        sp.on("pageerror", lambda e: serrs.append(str(e)))
        await sp.goto(BASE + "/#reset=" + link.split("#reset=")[1])
        await sp.wait_for_timeout(1500)
        t = await text(sp)
        check("the link opens a choose-a-password page", "Choose your password" in t, t[:200])
        await sp.fill("#rs-new", SAM_OWN)
        await sp.fill("#rs-again", "does not match at all")
        await sp.get_by_role("button", name="Save password").click()
        await sp.wait_for_timeout(500)
        check("two different entries are refused", "not the same" in await text(sp))
        await sp.fill("#rs-new", "short")
        await sp.fill("#rs-again", "short")
        await sp.get_by_role("button", name="Save password").click()
        await sp.wait_for_timeout(900)
        check("a short password is refused and says why", "15" in await text(sp), (await text(sp))[:300])
        await sp.fill("#rs-new", SAM_OWN)
        await sp.fill("#rs-again", SAM_OWN)
        await sp.get_by_role("button", name="Save password").click()
        await sp.wait_for_timeout(1200)
        check("a good password is accepted and goes to sign in", "Your password is set" in await text(sp), (await text(sp))[:200])
        check("the secret is gone from the address bar", "reset=" not in sp.url, sp.url)

        await sign_in(sp, "sam@example.com", SAM_FIRST)
        check("the password the owner typed no longer works", "do not match" in await text(sp))
        await sign_in(sp, "sam@example.com", SAM_OWN)
        t = await text(sp)
        check("Sam signs in with his own password", "The sources that shape your day" in t, t[:200])
        check("Sam never sees the owner's issue", "Antikythera" not in t and "Morning Issue" not in t and "Recall" not in t)
        codes = [(path, (await sctx.request.get(BASE + path)).status) for path in ("/issue/today", "/quiz/today", "/day")]
        check("the owner's data is refused to Sam", all(c == 403 for _p, c in codes), str(codes))
        await sp.screenshot(path=os.environ.get("SHOT", "signin.png"), full_page=True)

        await sp.evaluate("go('settings')")
        await sp.wait_for_timeout(300)
        t = await text(sp)
        check("Sam's account page offers the password and sign-out controls",
              "Change password" in t and "Sign out everywhere" in t and "People" not in t, t[:300])
        await sp.get_by_role("button", name="Sign out", exact=True).click()
        await sp.wait_for_timeout(1500)
        check("signing out returns to the form", await sp.locator("#li-pw").count() == 1)
        check("and the data stays closed", (await sctx.request.get(BASE + "/fruits/today")).status == 401)

        # the link cannot be used twice
        r = await api.post("/auth/reset", data={"secret": link.split("#reset=")[1], "new_password": "yet another long phrase 3"},
                           headers={"Origin": BASE})
        check("a reset link works only once", r.status == 422, str(r.status))

        small = await pg.evaluate(
            "[...document.querySelectorAll('#app button, #app input')]"
            ".filter(e=>e.getBoundingClientRect().height<44&&e.offsetParent!==null).map(e=>e.id||e.textContent.slice(0,20))"
        )
        check("controls are at least 44px tall", not small, ", ".join(small))
        check("no script errors", not errs and not serrs, "; ".join((errs + serrs)[:2]))
        await b.close()
    print("\n" + ("all passed" if not fails else f"{len(fails)} failed: " + ", ".join(fails)))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))
