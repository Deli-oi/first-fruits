"""End-to-end check of the preview against a running backend.

    cd backend && STORE=memory DEBUG=true API_TOKEN=testtok python -m uvicorn app.main:app --port 8765
    cd site && python -m http.server 8000
    python scripts/e2e_ui.py

Drives real clicks in headless Chrome: connect through the Settings screen, read the issue,
fail the recall, pass it on the second attempt, then open Today and the Evening Check.
Exits non-zero on the first failed expectation.
"""

import asyncio
import sys

from playwright.async_api import async_playwright

URL = "http://localhost:8000/index.html"
API = "http://localhost:8765"
TOKEN = "testtok"
fails: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


async def main() -> int:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 430, "height": 900})
        # Script errors are failures. Failed requests are not: this run deliberately sends a
        # wrong token and reads endpoints the server has no data for yet.
        errors: list[str] = []
        requests: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: requests.append(m.text) if m.type == "error" else None)

        await pg.goto(URL)
        await pg.wait_for_timeout(400)
        check("sample content loads", "First Fruits" in await pg.inner_text("#app"))

        # --- settings: type the server in by hand, the way he will on the phone
        print("settings")
        await pg.click("text=Settings")
        await pg.wait_for_selector("#su")
        await pg.fill("#su", "")
        await pg.type("#su", "localhost:8765")  # no scheme, as typed on a phone
        await pg.fill("#st", TOKEN)
        check("token is masked by default", await pg.get_attribute("#st", "type") == "password")
        await pg.click("button[aria-pressed='false']")
        check("Show reveals the token", await pg.get_attribute("#st", "type") == "text")
        check("url field skips autocapitalise", await pg.get_attribute("#su", "autocapitalize") == "off")
        check("url field has a label", await pg.locator("label[for='su']").count() == 1)

        await pg.click("#sv")
        await pg.wait_for_timeout(2500)
        txt = await pg.inner_text("#app")
        check("scheme-less address still connects", "Connected to localhost:8765" in txt, txt[:160])
        check("checks are listed", "Server answers" in txt and "Token accepted" in txt)

        # --- a wrong token must say so instead of silently showing samples
        await pg.fill("#st", "wrong-token")
        await pg.click("#sv")
        await pg.wait_for_timeout(2500)
        txt = await pg.inner_text("#app")
        check("bad token is named", "Token refused" in txt, txt[:160])

        await pg.fill("#st", TOKEN)
        await pg.click("#sv")
        await pg.wait_for_timeout(2500)

        async def answer(picks):
            """Pick option n (1-based) for each question, then press the primary button."""
            for n in picks:
                await pg.click(f".opt:nth-of-type({n})")
                await pg.click(".cta")

        # --- the morning run
        print("morning")
        await pg.click("text=‹ Notes")
        await pg.wait_for_timeout(300)
        home = await pg.inner_text("#app")
        check("home shows live mode", "Live" in home, home[:160])

        await pg.click("text=Morning Issue")
        await pg.wait_for_timeout(300)
        check("the wake step comes first", "Stand up" in await pg.inner_text("#app"))
        await pg.click("text=I'm already up")
        await pg.wait_for_timeout(300)
        check("issue renders articles", "Antikythera" in await pg.inner_text("#app"))

        # Read to me: stub the speech engine so the check is the same on a machine with no voices.
        await pg.evaluate("""() => { window.__said = []; window.__cancels = 0;
          window.SpeechSynthesisUtterance = function(t){ this.text = t; };
          speechSynthesis.speak = u => window.__said.push(u.text);
          speechSynthesis.cancel = () => { window.__cancels++; }; }""")
        check("Read to me is on the issue", await pg.locator("[data-read]").inner_text() == "Read to me")

        # Read to me uses the server's voice (the same Fish voice as Jarvis). Serve a tiny stand-in
        # for the audio and stub playback, then check the request, the button and stopping.
        asked = []
        async def serve_voice(route):
            asked.append(route.request.url)
            await route.fulfill(status=200, content_type="audio/mpeg", body=bytes.fromhex("fffb10c4") + bytes(100))
        await pg.route("**/issue/speak", serve_voice)
        await pg.evaluate("""() => { window.__played = 0; window.__paused = 0;
          HTMLMediaElement.prototype.play = function(){ window.__played++; return Promise.resolve(); };
          HTMLMediaElement.prototype.pause = function(){ window.__paused++; }; }""")
        await pg.click("[data-read]")
        await pg.wait_for_timeout(600)
        check("Read to me asks the server for the voice", len(asked) == 1, str(asked))
        check("it plays that audio", await pg.evaluate("window.__played") == 1)
        check("the phone's own voice stays silent", await pg.evaluate("window.__said.length") == 0)
        check("the button becomes Stop reading (server voice)", await pg.locator("[data-read]").inner_text() == "Stop reading")
        await pg.click("[data-read]")
        check("tapping again stops the audio", await pg.evaluate("window.__paused") >= 1
              and await pg.locator("[data-read]").inner_text() == "Read to me")
        await pg.unroute("**/issue/speak")

        # If the server's voice cannot be reached, the phone's own voice reads it instead.
        await pg.route("**/issue/speak", lambda route: route.abort())
        await pg.click("[data-read]")
        await pg.wait_for_timeout(800)
        said = await pg.evaluate("window.__said")
        check("it speaks the readings and the article", len(said) > 3 and any("Antikythera" in t for t in said), str(said[:3]))
        check("no piece is too long for iOS", all(len(t) < 400 for t in said), str(max(map(len, said))))
        check("the button becomes Stop reading", await pg.locator("[data-read]").inner_text() == "Stop reading")
        await pg.click("[data-read]")
        check("tapping again stops it", await pg.locator("[data-read]").inner_text() == "Read to me")
        await pg.click("[data-read]")
        await pg.evaluate("go('home')")
        check("leaving the issue stops it", await pg.evaluate("readState") == "")
        await pg.evaluate("go('issue')")

        await pg.evaluate("readDone=true;go('recall')")
        await pg.wait_for_timeout(300)
        for _ in range(8):  # every answer wrong
            await pg.click(".opt:nth-of-type(4)")
            await pg.click(".cta")
        await pg.wait_for_timeout(1500)
        txt = await pg.inner_text("#app")
        check("first attempt fails", "Second attempt" in txt, txt[:160])
        check("the retry does not show the right answers",
              "Right answer" not in txt and "Sample explanation" not in txt, txt[:200])
        check("it says when they will appear", "appear once this is settled" in txt)

        await pg.click("text=Second attempt")
        await pg.wait_for_timeout(300)
        for i in [0, 1, 0, 1, 1, 0, 1, 1]:  # the demo issue's answers
            await pg.click(f".opt:nth-of-type({i + 1})")
            await pg.click(".cta")
        await pg.wait_for_timeout(1500)
        txt = await pg.inner_text("#app")
        check("second attempt unlocks the day", "The day is open" in txt, txt[:160])

        # --- feedback once the gate has settled, then earlier days coming back
        print("feedback and review")
        check("a perfect score has nothing missed", "Missed" not in txt and "Got right (8)" in txt, txt[:200])
        await pg.click("text=Got right (8)")
        txt = await pg.inner_text("#app")
        check("the explanation shows once settled", "Sample explanation" in txt, txt[:200])
        check("only the question that has a reason shows one", await pg.locator(".why").count() == 1)
        check("a review is offered", "Review 3 earlier questions" in txt, txt[-200:])
        await pg.click("text=Review 3 earlier questions")
        await pg.wait_for_timeout(300)
        txt = await pg.inner_text("#app")
        check("it says it is practice", "never affects the unlock" in txt, txt[:200])
        check("it names the day it came from", "Earlier question 1 of 3" in txt)
        await answer([1, 2, 4])  # q0 and q1 right, q2 wrong (its answer is the first option)
        await pg.wait_for_timeout(1200)
        txt = await pg.inner_text("#app")
        check("review shows what was missed", "Missed (1)" in txt and "Got right (2)" in txt, txt[:200])
        check("review states the right answer", "Right answer" in txt)
        due_after = await pg.evaluate("api('/quiz/review').then(r => r.json()).then(j => j.length)")
        check("answered cards are no longer due", due_after == 0, str(due_after))

        await pg.click("text=Open Today")
        await pg.wait_for_timeout(300)
        today = await pg.inner_text("#app")
        check("breakfast block is protected", "Breakfast" in today)
        check("calendar events show", "Lecture" in today, today[:200])
        check("overlapping events are flagged", "overlap" in today, today[:300])

        await pg.evaluate("go('evening')")
        await pg.wait_for_timeout(300)
        eve = await pg.inner_text("#app")
        check("evening check lists tasks", "Reply to the recruiter" in eve, eve[:200])
        check("auto-detected work is marked", "Detected" in eve, eve[:200])

        await pg.evaluate("go('mail')")
        await pg.wait_for_timeout(300)
        check("mail from the day plan", "Interview scheduling" in await pg.inner_text("#app"))

        await pg.evaluate("go('files')")
        await pg.wait_for_timeout(300)
        check("empty files screen explains itself", "Nothing recent" in await pg.inner_text("#app"))

        # --- passing with misses: the case feedback exists for
        await pg.evaluate("api('/dev/seed', {method: 'POST'}).then(() => boot())")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("readDone=true;go('recall')")
        await pg.wait_for_timeout(300)
        await answer([1, 2, 1, 1, 2, 1, 2, 1])  # q3 and q7 wrong: 6 of 8, which passes
        await pg.wait_for_timeout(1500)
        txt = await pg.inner_text("#app")
        check("six of eight opens the day", "75%" in txt and "The day is open" in txt, txt[:160])
        check("both misses are listed first", "Missed (2)" in txt and "Got right (6)" in txt, txt[:300])
        check("a miss says what he chose and what was right",
              txt.count("You chose") == 2 and txt.count("Right answer") == 2, txt[:400])

        # --- running out of tries still teaches
        await pg.evaluate("api('/dev/seed', {method: 'POST'}).then(() => boot())")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("readDone=true;go('recall')")
        await pg.wait_for_timeout(300)
        await answer([4] * 8)
        await pg.wait_for_timeout(1500)
        await pg.click("text=Second attempt")
        await pg.wait_for_timeout(300)
        await answer([4] * 8)
        await pg.wait_for_timeout(1500)
        txt = await pg.inner_text("#app")
        check("two failed attempts lock", "Two attempts used" in txt, txt[:160])
        check("and then show every right answer", "Missed (8)" in txt, txt[:200])
        check("a locked screen offers the logged skip", "Emergency skip" in txt)

        # the floating Note button must not sit over the last control on a long screen
        await pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await pg.wait_for_timeout(250)
        hit = await pg.evaluate("""() => {
          const fab = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'Note');
          const bs = [...document.querySelectorAll('#app .cta')];
          if (!fab || !bs.length) return 'missing';
          const f = fab.getBoundingClientRect(), l = bs[bs.length - 1].getBoundingClientRect();
          const overlap = !(f.right < l.left || f.left > l.right || f.bottom < l.top || f.top > l.bottom);
          return overlap ? 'overlap' : 'clear';
        }""")
        check("the Note button does not cover the last control", hit == "clear", hit)

        # --- early fish loading based on one step before
        print("voice")
        speaks: list[str] = []
        pg.on("request", lambda r: speaks.append(r.url) if "/jarvis/speak" in r.url else None)
        await pg.evaluate("boot()")
        await pg.wait_for_timeout(2000)
        await pg.evaluate("readDone=true;go('recall')")
        await pg.wait_for_timeout(300)
        total = await pg.evaluate("DATA.quiz.length")
        for _ in range(total - 3):  # stop one short of the second to last question
            await pg.click(".opt:nth-of-type(1)")
            await pg.click(".cta")
            await pg.wait_for_timeout(60)
        check("nothing fetched before the trigger", len(speaks) == 0, f"{len(speaks)} early")

        await pg.click(".opt:nth-of-type(1)")
        await pg.click(".cta")  # lands on the second to last question
        await pg.wait_for_timeout(1500)
        check("second to last question starts the fetch", len(speaks) == 1, f"{len(speaks)} requests")
        check("the fetch is silent", await pg.evaluate("voiceState") == "")
        check("the audio is in hand", bool(await pg.evaluate("voiceUrl")))

        await pg.evaluate("unlocked=true;go('today')")
        await pg.wait_for_timeout(300)
        mark = len(speaks)
        await pg.locator("[data-voice]").click()
        await pg.wait_for_timeout(1000)
        check("playing reuses the prefetch", len(speaks) == mark, f"{len(speaks) - mark} extra")
        await pg.evaluate("stopSpeech()")

        # --- and with nothing prefetched, two taps must still make one request
        await pg.evaluate("boot()")
        await pg.wait_for_timeout(2000)
        await pg.evaluate("unlocked=true;go('today')")
        await pg.wait_for_timeout(300)
        mark = len(speaks)
        btn = pg.locator("[data-voice]")
        await btn.click()
        await btn.click()  # the double tap that used to play it twice, over itself
        await pg.wait_for_timeout(1500)
        check("two taps make one request", len(speaks) - mark <= 1, f"{len(speaks) - mark} requests")
        check("voice state is not stuck", await pg.evaluate("voiceState") in ("", "loading", "playing"))
        await pg.evaluate("stopSpeech()")

        # --- the day log
        print("day log")
        await pg.evaluate("go('log')")
        await pg.wait_for_timeout(300)
        await pg.fill("#jt", "move the gym to six and draft a yes to Alyssa")
        posts: list[str] = []
        pg.on("request", lambda r: posts.append(r.url) if r.url.endswith("/notes") and r.method == "POST" else None)
        await pg.click("#jsave")
        await pg.click("#jsave")  # same guard, different button
        await pg.wait_for_timeout(1500)
        check("one note per tap", len(posts) == 1, f"{len(posts)} posts")
        txt = await pg.inner_text("#app")
        check("the note is listed", "move the gym to six" in txt, txt[:200])

        await pg.reload()
        await pg.wait_for_timeout(2500)
        await pg.evaluate("go('log')")
        await pg.wait_for_timeout(400)
        check("the note survives a reload", "move the gym to six" in await pg.inner_text("#app"))

        # --- handing the day over: the entry has to visibly move, below the button, ticked
        sends: list[str] = []
        pg.on("request", lambda r: sends.append(r.url) if "/notes/process-now" in r.url else None)
        btn = pg.locator("#jsend")
        check("the send button is live while something waits", await btn.is_enabled())
        # Two taps in the same tick, which is what a real double-tap is: the button has not
        # been re-rendered as disabled yet, so only the in-code guard can stop the second.
        await pg.evaluate("processNow();processNow()")
        await pg.wait_for_timeout(1800)
        check("a double tap hands over once", len(sends) == 1, f"{len(sends)} posts")

        txt = await pg.inner_text("#app")
        check("the hand-over is confirmed", "10:30 run acts on it" in txt, txt[:200])
        check("the entry is ticked", "\u2713" in txt, txt[:200])
        check("it moved to handed over", "Handed over" in txt and "Waiting," not in txt, txt[:200])
        check("the button stops offering", not await btn.is_enabled())

        # the confirmation must sit below the button he pressed, not above it
        order = await pg.evaluate(
            "(()=>{const b=document.querySelector('#jsend');"
            "const h=[...document.querySelectorAll('h2')].find(e=>e.textContent.startsWith('Handed over'));"
            "return h? b.compareDocumentPosition(h) & Node.DOCUMENT_POSITION_FOLLOWING ? 'below':'above' : 'missing'})()"
        )
        check("handed-over entries render below the button", order == "below", order)

        await pg.reload()
        await pg.wait_for_timeout(2500)
        await pg.evaluate("go('log')")
        await pg.wait_for_timeout(400)
        txt = await pg.inner_text("#app")
        check("the hand-over survives a reload", "Handed over" in txt and "\u2713" in txt, txt[:200])

        await pg.evaluate("go('home')")
        await pg.wait_for_timeout(300)
        check("the note button is on every screen", await pg.locator(".jot").count() == 1)

        # --- forgetting the server goes back to samples
        await pg.evaluate("go('settings')")
        await pg.wait_for_timeout(300)
        await pg.click("text=Forget this server")
        await pg.wait_for_timeout(800)
        check("forget returns to sample content", "Not connected" in await pg.inner_text("#app"))

        # --- a diagram from the database must render, and must not carry script with it
        hostile = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 40' onload='window.__x=1'>"
                   "<script>window.__y=1</script><rect x='2' y='2' width='96' height='36' fill='none' "
                   "stroke='currentColor'/><text x='50' y='25' text-anchor='middle'>cache</text>"
                   "<a href='javascript:window.__z=1'><circle cx='10' cy='10' r='3'/></a></svg>")
        await pg.evaluate(
            "s => { DATA.articles[0].svg = s; go('issue'); }", hostile
        )
        await pg.wait_for_timeout(300)
        check("the diagram renders", await pg.locator("figure.fig svg").count() == 1)
        check("its label survives", "cache" in await pg.inner_text("figure.fig"))
        check("the onload attribute is stripped", await pg.evaluate("window.__x === undefined"))
        check("the script element is stripped", await pg.evaluate("window.__y === undefined"))
        check("no script element remains", await pg.locator("figure.fig script").count() == 0)
        anchors = await pg.evaluate(
            "[...document.querySelectorAll('figure.fig [href]')].map(e => e.getAttribute('href'))"
        )
        check("javascript hrefs are stripped", all("javascript:" not in (h or "") for h in anchors), str(anchors))

        # --- the dark theme has to be legible, not just present
        dark = await b.new_page(viewport={"width": 430, "height": 900}, color_scheme="dark")
        await dark.goto(URL)
        await dark.wait_for_timeout(600)
        bg = await dark.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--paper').trim()")
        ink = await dark.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--ink').trim()")
        check("dark theme applies", bg == "#15120d" and ink == "#ece3d2", f"{bg} / {ink}")
        await dark.screenshot(path="/tmp/ui_dark.png")
        await dark.close()

        # --- a configured server that does not answer must never be papered over with samples.
        # Point at the static file server: it is reachable but answers 404 to every API path.
        print("degraded")
        await pg.evaluate(
            "localStorage.setItem('wk', JSON.stringify({url:'http://localhost:8000', token:'testtok'}))"
        )
        await pg.reload()
        await pg.wait_for_timeout(3000)
        txt = await pg.inner_text("#app")
        check("the failure is announced", "Not showing live data" in txt, txt[:200])
        check("the reason is named", "issue" in txt.lower())

        await pg.evaluate("go('issue')")
        await pg.wait_for_timeout(400)
        txt = await pg.inner_text("#app")
        check("the issue screen refuses to fake it", "will not stand in sample content" in txt, txt[:200])
        check("no sample article is shown", "Antikythera" not in txt and "central banks" not in txt, txt[:200])

        await pg.evaluate("go('home')")
        await pg.wait_for_timeout(300)
        check("the banner is on every screen", "Not showing live data" in await pg.inner_text("#app"))

        await pg.evaluate("localStorage.removeItem('wk')")
        await pg.reload()
        await pg.wait_for_timeout(1500)
        txt = await pg.inner_text("#app")
        check("no stale live-data warning", "Not showing live data" not in txt, txt[:160])
        check("unconnected samples are labelled", "Sample content, not your issue" in txt, txt[:200])
        await pg.evaluate("go('issue')")
        await pg.wait_for_timeout(300)
        check("the label is on the issue screen too", "Sample content, not your issue" in await pg.inner_text("#app"))

        # --- Terms come before the article, in both render paths, and the summary is a real
        # control so it has to move under a press like everything else.
        print("terms")
        await pg.evaluate("() => go('issue')")
        await pg.wait_for_timeout(400)
        check("terms block is present", await pg.locator("#app details.terms").count() >= 1)
        check("it is open by default", await pg.locator("#app details.terms[open]").count() >= 1)
        check("it names how many terms", "Terms first (2)" in await pg.inner_text("#app"))
        html = await pg.inner_html("#app")
        check("terms come before the article body",
              html.index("Terms first") < html.index("A central bank cares"))
        box = await pg.locator("#app details.terms summary").first.bounding_box()
        check("summary meets the 44px target", box["height"] >= 44, str(box["height"]))

        # --- LaTeX in an article has to render, fail safely, and not be an injection route.
        # The body is passed as an argument, not embedded in a JS string: escaping backslashes
        # through Python into JS into LaTeX is how the first version of this test lied to me.
        print("maths")
        body = [
            "Inline, the mass energy relation $E = mc^2$ sits in the sentence.",
            r"$$\int_0^1 x^2\,dx = \frac{1}{3}$$",
            r"A broken one: $\frac{1}{$ should show its source.",
            r"And a hostile one: $\href{javascript:window.__pwn=1}{click}$",
            r"It costs \$40 a month and the ratio is $3/4$.",
        ]
        await pg.evaluate("b => { DATA.articles[0].body = b; go('issue'); }", body)
        await pg.wait_for_timeout(700)
        # three render: the inline one, the display one, and the hostile one, which KaTeX
        # renders as ordinary maths with the link dropped because trust is off. The fourth,
        # the malformed one, falls back to its source instead.
        check("four of the five render as maths", await pg.locator("#app math").count() == 4,
              str(await pg.locator("#app math").count()))
        check("display maths is a block", await pg.locator("#app math[display=block]").count() == 1)
        check("the raw delimiters are gone", "$E = mc^2$" not in await pg.inner_text("#app"))
        check("broken maths shows its source", await pg.locator("#app code.tex").count() == 1)
        txt = await pg.inner_text("#app")
        check("an escaped dollar prints as a dollar", "$40 a month" in txt and "\\$40" not in txt,
              txt[txt.find("costs")-5:txt.find("costs")+40] if "costs" in txt else "no match")
        check("no javascript href survives", await pg.evaluate(
            "[...document.querySelectorAll('#app [href]')].every(e => !/javascript:/i.test(e.getAttribute('href')||''))"))
        check("nothing executed", await pg.evaluate("window.__pwn === undefined"))

        # The archive renders the raw server document, where body is one string split on blank
        # lines, not the array the live path builds. Different line, so it gets its own check.
        doc = {"date": "2026-11-28", "readings": [{"reference": "Test"}], "reflection": "r",
               "articles": [{"kind": "tech", "title": "Stringy body", "svg": "",
                             "terms": [{"term": "Big O", "short": "How cost grows with input size."}],
                             "body": "Prose first.\n\n"
                                     r"The bound is $O(n \log n)$ here." "\n\n"
                                     r"$$e^{i\pi} + 1 = 0$$"}]}
        await pg.evaluate("d => { archIssue = d; go('archive'); }", doc)
        await pg.wait_for_timeout(500)
        check("maths renders from a string body too", await pg.locator("#app math").count() == 2,
              str(await pg.locator("#app math").count()))
        check("its display maths is a block too",
              await pg.locator("#app math[display=block]").count() == 1)
        check("terms render from the archive document too",
              await pg.locator("#app details.terms dt").count() == 1)

        # --- every tappable thing must visibly give way under a press
        print("press feedback")

        async def pressed_transform(selector: str) -> str:
            el = pg.locator(selector).first
            await el.wait_for(state="visible", timeout=5000)
            await el.scroll_into_view_if_needed()
            box = await el.bounding_box()
            if not box:
                return f"no box for {selector}"
            await pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            await pg.mouse.down()
            await pg.wait_for_timeout(90)
            t = await el.evaluate("e => getComputedStyle(e).transform")
            await pg.mouse.up()
            return t

        await pg.evaluate("localStorage.removeItem('wk'); boot()")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("go('home')")   # rows only exist on the folder list
        await pg.wait_for_timeout(400)
        for name, sel in (
            ("list row", ".row"),
            ("banner button", ".warn button"),
            ("note button", ".jot"),
        ):
            t = await pressed_transform(sel)
            check(f"{name} moves on press", t not in ("none", "matrix(1, 0, 0, 1, 0, 0)"), t)

        await pg.evaluate("go('issue')")
        await pg.wait_for_timeout(400)
        t = await pressed_transform(".terms summary")
        check("terms summary moves on press", t not in ("none", "matrix(1, 0, 0, 1, 0, 0)"), t)

        await pg.evaluate("go('settings')")
        await pg.wait_for_timeout(400)
        for name, sel in (("primary button", ".cta"), ("show toggle", ".inrow button"), ("back button", ".bar button")):
            t = await pressed_transform(sel)
            check(f"{name} moves on press", t not in ("none", "matrix(1, 0, 0, 1, 0, 0)"), t)

        # and a row that is only text must not pretend to be pressable
        await pg.evaluate("go('mail')")
        await pg.wait_for_timeout(400)
        if await pg.locator(".row.static").count():
            t = await pressed_transform(".row.static")
            check("static rows stay still", t in ("none", "matrix(1, 0, 0, 1, 0, 0)"), t)

        await pg.screenshot(path="/tmp/ui_settings.png", full_page=True)
        check("no script errors", not errors, "; ".join(errors[:3]))
        print(f"  note  {len(requests)} failed requests, expected from the wrong-token check")
        await b.close()

    print("\n" + ("all checks passed" if not fails else f"{len(fails)} failed: " + ", ".join(fails)))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))
