"""End-to-end check of the copy the backend serves at its own origin.

    cd backend && STORE=memory DEBUG=true API_TOKEN=testtok python -m uvicorn app.main:app --port 8765
    curl -XPOST -H 'Authorization: Bearer testtok' localhost:8765/dev/seed
    python scripts/e2e_hosted.py

This is the path that needs no setting up: open /go/<token> once in a window and that window
stays signed in, with no address to type and nothing to keep in sync against another window.
scripts/e2e_ui.py covers the GitHub Pages copy, which still needs an address and a token.
"""

import asyncio, sys
from playwright.async_api import async_playwright
fails=[]
def check(n, ok, d=""):
    print(("  ok   " if ok else "  FAIL ")+n+((" — "+d) if d and not ok else "")); ok or fails.append(n)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
        pg=await b.new_page(viewport={"width":430,"height":932})
        errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))

        # a brand new window, nothing stored, exactly like a fresh Home Screen install
        await pg.goto("http://localhost:8765/")
        await pg.wait_for_timeout(2500)
        txt = await pg.inner_text("#app")
        check("unauthenticated window is told, not faked", "Not showing live data" in txt or "Token refused" in txt or "Sign in" in txt, txt[:160])

        # the one link
        await pg.goto("http://localhost:8765/go/testtok")
        await pg.wait_for_timeout(2800)
        txt = await pg.inner_text("#app")
        check("the link lands on the app", "First Fruits" in txt, txt[:160])
        check("no warning banner", "Not showing live data" not in txt and "Sample content" not in txt, txt[:200])
        check("it is live", "Live" in txt, txt[:200])

        await pg.evaluate("go('issue')"); await pg.wait_for_timeout(400)
        t=await pg.inner_text("#app"); check("real issue, not the sample", "Retrieval practice" in t or "central banks" in t, t[:160])

        # a reload with no link keeps working: the cookie is the credential
        await pg.goto("http://localhost:8765/"); await pg.wait_for_timeout(2500)
        check("still signed in after a plain reload", "Live" in await pg.inner_text("#app"))

        await pg.evaluate("go('settings')"); await pg.wait_for_timeout(400)
        s = await pg.inner_text("#app")
        check("settings asks for nothing", "nothing to connect" in s, s[:200])
        check("no address field", await pg.locator("#su").count() == 0)

        await pg.screenshot(path="/tmp/hosted.png")
        check("no script errors", not errs, "; ".join(errs[:2]))
        await b.close()
    print("\n"+("all passed" if not fails else f"{len(fails)} failed: "+", ".join(fails)))
    return 1 if fails else 0
sys.exit(asyncio.run(main()))
