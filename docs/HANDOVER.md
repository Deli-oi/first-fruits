# First Fruits: handover

Written 30 November 2026, at the point Eli moved from a cloud chat session to his own computer.
Point Claude Code at this file first, then at `CLAUDE.md`, then at `docs/DECISIONS.md`. Everything in
here is checked against the repo and the live systems on the day it was written; the section
"What was and was not observed" says exactly which parts.

This file contains **no secrets and must never be given any**. Names of variables, yes. Values, no.

---

## 1. What this is

First Fruits (called Wake-Up and Smart Alarm until 30 November; see section 13) is a personal
morning system for one person, Eli. It has five parts:

1. A 7:00 alarm (iOS, AlarmKit; not yet verified on a device).
2. A 15-minute daily issue: that day's Catholic Mass readings, plus **two** articles. Article one
   is a deep technical piece (at least 1,500 words, with a "terms first" glossary above it).
   Article two is a short nutrition or fitness piece (300 to 500 words).
3. A recall quiz gate: 8 questions on the issue, 70 percent to unlock, two attempts, and a logged
   emergency skip. After it settles, the app shows the right answers and a reason for each, and
   earlier days' questions come back on a spaced schedule (FSRS) as practice.
4. An opt-in voice: **Jarvis** (a spoken rundown of the day, Fish Audio, costs credits) and
   **Read to me** (the phone's own voice reads the whole issue aloud, free).
5. A protected breakfast block and a 10:30 pm evening check that marks tasks done from evidence
   and acts on a day log Eli writes during the day.

**Update 30 Nov 2026 (later that day):** fruits changed this for the new feature; read `docs/FRUITS.md` and `docs/DECISIONS.md` ("Fruits: ...") first. The rest of this paragraph is true of the issue and the evening check only.

The design constraint that shaped the issue and the evening check: **the backend never calls an AI API.** All the
thinking runs as two scheduled tasks on Eli's Claude account, which write straight into MongoDB
Atlas. The backend reads, grades, schedules reviews and serves the app. Zero Anthropic API spend.

## 2. How a day flows

All times America/New_York.

| Time | What runs | Where |
|---|---|---|
| 05:05, 05:25 | Fetch and store the day's Mass readings from the USCCB feed | Backend (APScheduler, in the Railway container) |
| 05:37 | **Daily issue**: write the issue, day plan and carried-over tasks into Atlas | Scheduled task on Eli's Claude account |
| 06:00 | Backend's own issue job. Skipped on purpose when no Anthropic key is set (none is) | Backend |
| 07:00 | Alarm, then the wake step, then the issue, then the quiz | The app |
| 07:35 to 08:00 | Breakfast, coffee, walk (a protected block) | The app's day plan |
| 22:20 | Backend marks tasks done from sources it can reach (GitHub). Returns at once when none is configured | Backend |
| 22:27 | **Evening check**: marks tasks done on evidence, acts on the day log, writes the summary | Scheduled task on Eli's Claude account |

The 22:20 job must stay before the 22:27 one. The first night the order was reversed, the backend
overwrote the automation's summary with an emptier one.

## 3. Repo map

Repo: `github.com/Deli-oi/smart-alarm`, branch `main`. Every push to `main` redeploys the backend.

```
CLAUDE.md                  Rules written from real failures. Read before changing anything.
README.md
automation/
  daily-issue.md           The repo copy of the 05:37 prompt. See section 8: it has a twin.
  evening-check.md         The repo copy of the 22:27 prompt.
backend/                   Python 3.11+, FastAPI, PyMongo async, APScheduler, py-fsrs, Pydantic v2
  app/main.py              Routes, lifespan, the /go/{key} sign-in link
  app/models.py            The shapes the scheduled tasks write. Treat as the contract.
  app/store.py, db.py      Mongo and in-memory stores (STORE=memory for local work)
  app/recall.py            Quiz grading, the gate, FSRS scheduling
  app/schedule.py          APScheduler setup (Mongo job store, misfire_grace_time 3600)
  app/jobs.py, evening.py, issue_builder.py, briefing.py, daylog.py, regularity.py
  app/sources/usccb.py     Readings feed
  app/llm.py               Fish Audio speech only. No Claude calls.
  app/vault.py, oauth/     Encrypted token vault for future OAuth sources (built, not used live)
  app/static/              The hosted copy of the app. Generated. Committed.
  tests/                   91 tests, including test_startup.py which runs the real lifespan
preview/
  template.html            THE SOURCE of the web app. One file: HTML, CSS, JS.
  build.py                 Builds both outputs below. Run it from inside preview/.
  assets/                  Icons, vendored KaTeX 0.19.1
site/                      Generated: the GitHub Pages copy (needs a server address and token)
ios/                       SwiftUI app and a Swift core package. Built on Mac CI only so far.
scripts/
  e2e_ui.py                Browser test of the Pages build (headless Chrome via Playwright)
  e2e_hosted.py            Browser test of the hosted build (cookie sign-in)
docs/
  DECISIONS.md             WHY things are the way they are. 377 lines. Read it.
  HANDOVER.md              This file
  AUTOMATION.md            The two scheduled tasks
  DEPLOY.md                Railway, variables, local dev
  READER-PROFILE.md        Who the issue is written for (level only, no personal detail)
  PROGRESS.md              Older status log. Partly stale: this file supersedes its "not yet verified"
  CONNECTORS.md, NANGO.md  Research on OAuth sources
  VOICE.md                 Fish voice candidates
  UI-REVIEW.md             The 28 November UI audit
  RESEARCH.md              The 28 November reevaluation (alternative stacks, connectors, ideas)
```

**Never edit `site/` or `backend/app/static/` by hand.** Edit `preview/template.html`, then run
`cd preview && python build.py`. Both outputs are committed and CI fails if they differ from a
fresh build.

## 4. Live infrastructure

| Thing | Value |
|---|---|
| App and API URL | `https://backend-production-266d0153.up.railway.app` |
| Railway project | `wake-up`, id `b0ae7a28-d127-46b8-8e72-a5db30c3d057` |
| Railway service | `backend`, id `a96aa7f6-3542-492c-8ca4-3d8605cb5740` |
| Railway environment | `production`, id `7df7deac-6dc1-4904-9aea-c4c894c0c483` |
| Atlas project id | `6b08e756a5de7d669fd15af7` |
| Atlas cluster | `Smart-Alarm` (free tier, network access open to all IPs so Railway can connect) |
| Database | `smart_alarm` |
| Health check | `GET /health`; Railway gates each deploy on it |
| Scheduled task, daily issue | `trig_01QhkvYRJbWE6STyvA3PUhKB`, "First Fruits daily issue", 05:37 |
| Scheduled task, evening | `trig_015NsDzu1fDv9zENDoYnpHSQ`, "First Fruits evening check", 22:27 |
| Voice | Fish Audio, voice id in `FISH_VOICE_ID` (default in `config.py`) |

**Run exactly one instance of the backend.** APScheduler has no cross-process locking; two
replicas would double-fire or drop jobs. The real fix (a separate cron service that exits when
done) is not built.

Collections in `smart_alarm`: `issues`, `readings`, `day_plans`, `tasks`, `summaries`, `notes`,
`day_log`, `quiz_attempts`, `quiz_cards` (FSRS state), `skips`, `source_records`, `devices`, and
`apscheduler_jobs` (the scheduler's own store). The scheduled tasks write `issues`, `day_plans`,
`tasks`, `summaries`, and update `notes` and `day_log`. The exact shapes are in `models.py` and in
the two prompts.

HTTP routes (everything except `/health`, `/go/{key}`, `/` and static files needs the bearer token
or the cookie): `/issue/today`, `/issue/{day}`, `/issues`, `/quiz/today`, `/quiz/submit`,
`/quiz/review` (GET and POST), `/quiz/skip`, `/quiz/skips`, `/notes` and friends, `/tasks/today`,
`/tasks/{id}`, `/jarvis/briefing`, `/jarvis/speak`, `/readings/today`, `/regularity`,
`/evening/summary`, `/day`, and `/dev/seed` (debug only).

## 5. Secrets and environment variables

**Nothing below has a value, on purpose.** I could not read any value from where I worked
(Railway's connector returns variable names only), and none belongs in the repo.

### Where the real values are, in order of preference

1. **Railway dashboard**: project `wake-up`, service `backend`, **Variables** tab. This is the one
   place that holds all of the backend's secrets together.
2. **Railway CLI** on your computer, from the repo folder after `railway link`:
   `railway variables --kv > backend/.env` writes them all as a local `.env`. That file is
   gitignored (`.env` and `*.env` are in `.gitignore`). Check `git status` shows nothing new.
3. Atlas and Fish dashboards, for the two that you may need to regenerate (below).

### The variables

| Name | Secret? | Set in Railway | What it is | If you need a fresh one |
|---|---|---|---|---|
| `MONGODB_URI` | **yes** (contains the database password) | yes | Atlas connection string | Atlas, Database Access, edit the user's password, then rebuild the string and update Railway |
| `MONGODB_DB` | no | yes | `smart_alarm` | n/a |
| `API_TOKEN` | **yes** | yes | Bearer token the app sends. Also the key in the `/go/<API_TOKEN>` sign-in link | Generate a long random string, set it in Railway, then open the new `/go/` link once in every browser or Home Screen install |
| `TOKEN_ENC_KEY` | **yes** | yes | Fernet key encrypting stored OAuth tokens. Not used by anything live yet | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Nothing is encrypted with it yet, so changing it today loses nothing |
| `FISH_API_KEY` | **yes** | yes | Fish Audio, for Jarvis speech | Fish Audio dashboard, API keys |
| `FISH_VOICE_ID` | no | yes | Voice to use | See `docs/VOICE.md` |
| `TIMEZONE` | no | yes | `America/New_York` | n/a |
| `STORE` | no | yes | `mongo` in production, `memory` locally | n/a |
| `ENFORCE_GATE` | no | **not set** (defaults off) | Makes the quiz lock real | See `docs/DECISIONS.md`, "The lock is built but switched off" |
| `GITHUB_USER`, `GITHUB_TOKEN` | **yes** (token) | **not set** | Lets the 22:20 job count commits as evidence. Read-only token is enough | Create a fine-grained read-only token on GitHub for `Deli-oi/smart-alarm` |
| `ANTHROPIC_API_KEY` | yes | **not set, deliberately** | The backend must not call Claude. Leave it unset | n/a |
| `ICS_URL`, `GMAIL_USER`, `GMAIL_APP_PASSWORD` | yes | **not set, deliberately** | Old route for calendar and mail. The scheduled tasks read these through their own connectors now | n/a |
| `NANGO_*`, `DEBUG`, `CORS_ORIGINS` | no | not set | Future OAuth broker, dev flag, CORS list | n/a |

Railway also injects `RAILWAY_*` variables on its own. Ignore them locally.

### Things you gave me in chat that you still need to act on

- **The Atlas database password and the Fish Audio key were pasted into the chat earlier.** Treat
  both as exposed. Rotate them: new Atlas password (update `MONGODB_URI` in Railway), new Fish key
  (update `FISH_API_KEY` in Railway). After changing Railway, the service redeploys by itself;
  check `/health` afterwards.
- The scheduled tasks reach Atlas through the **MongoDB Atlas connector on your Claude account**,
  not through `MONGODB_URI`. Rotating the database password does not break them if the connector
  uses its own Atlas login; if a morning run fails to write after a rotation, look there first.
- Your Claude Code needs its own environment for local work. Use `railway variables --kv` as
  above, or for UI-only work skip secrets entirely: `STORE=memory DEBUG=true API_TOKEN=testtok`
  needs no database and no keys.

## 6. Running it on your computer

    git clone https://github.com/Deli-oi/smart-alarm && cd smart-alarm
    python -m venv .venv && source .venv/bin/activate
    pip install -e "backend[dev]"
    pip install playwright && playwright install chromium     # only for the browser tests

Run the backend with no database or keys:

    cd backend
    STORE=memory DEBUG=true API_TOKEN=testtok python -m uvicorn app.main:app --port 8765
    curl -XPOST -H 'Authorization: Bearer testtok' localhost:8765/dev/seed   # a demo day

Tests and checks (CI runs the first three; run all of them before pushing):

    cd backend && pytest -q                                   # 91 tests
    ruff check --select F,E9 backend/app backend/tests scripts preview
    python -c "from app.main import app; from app.schedule import make_scheduler; make_scheduler()"   # from backend/
    cd site && python -m http.server 8000                     # then, from the repo root:
    python scripts/e2e_ui.py                                  # needs the backend above, seeded
    python scripts/e2e_hosted.py

The two e2e scripts hard-code `/usr/bin/google-chrome` as the browser path. On your computer,
change `executable_path=` to your Chrome, or delete it to use Playwright's own Chromium.
Restart and re-seed the memory backend before re-running `e2e_ui.py`; it consumes the attempts.

UI changes: edit `preview/template.html`, then `cd preview && python build.py`, then run both e2e
scripts, then commit the template and both generated outputs together.

## 7. Deploying and checking a deploy

Push to `main`. Then check **three** things, because they disagreed for three commits in a row
on 28 November and the summary said "CI green, redeployed" while the app served sample content:

1. GitHub Actions (`gh run list`): backend, pages and ios workflows.
2. The Railway deployment itself: dashboard, or `mcp__Railway__get-status` and `list-deployments`.
   The one that matters is the deployment for your commit being `SUCCESS`.
3. The running app: `GET /health` returns 200, and the Railway logs show "Application startup
   complete". A single failed health check during boot is normal; it retries.

The sandbox I worked in could not reach the Railway host. From your computer you can simply open
the URL.

## 8. The scheduled tasks: the part that is easiest to break

Two scheduled tasks on Eli's Claude account do the AI work. Each run is a **fresh session** with
no memory of any conversation; the prompt is all it has.

- The live prompt and `automation/*.md` are **two copies of the same text**. The live one is the
  repo file with line breaks inside paragraphs removed. Change both together, always. A prompt
  that drifts from its repo copy is exactly the kind of silent failure this project keeps paying
  for (`docs/DECISIONS.md`, "The live prompt and automation/daily-issue.md are two copies").
- Updating a live prompt needs the **whole prompt text** in the update call. A partial edit is not
  possible. After updating, read the result back and compare it to the repo copy.
- **A scheduled run has nobody to answer a permission prompt.** Any call that needs approval hangs
  until it times out, and then the run reports success having written nothing. That cost the morning
  of 28 November. Hence: never use `delete-many`, `drop-*`, or any web fetch where the backend can do
  the fetching; write with `update-many` and `upsert: true`. Do not grant the tasks standing
  delete permission.
- **"The run succeeded" proves nothing.** Check Atlas for the documents it should have written.
- Their limits, set by Eli and not to be widened: they only READ Gmail and Calendar. They never send
  or reply to email (drafts only), never delete or trash anything, never change or decline an
  invitation, and never edit his files.
- The 05:37 task skips rebuilding an issue only if **all four** hold: bodies at least 1,800 words,
  every article kind is `tech`, `howto` or `body`, article one has a non-empty `terms` list, and
  every question has an `explanation`. Each part exists because a wrong issue once passed a weaker guard.
- Scheduled-task schedules have an hourly floor, so anything more frequent than that is not
  possible, which is why "send the day log to Claude now" only sets a flag the 22:27 run reads.

## 9. The daily issue: what it must contain

Article one: kind `tech` or `howto`, at least 1,500 words, one layer under the headline to mechanism,
with worked numbers. A `terms` list of 3 to 12 entries defined in one line each, shown above the body.
Article two: kind `body`, 300 to 500 words, names the study and its size and says what it does not
show. Both may carry an `svg` diagram (under 8 KB, `currentColor`, no scripts). Maths is LaTeX
between `$...$` and `$$...$$`, rendered to MathML by vendored KaTeX; a literal dollar sign is `\$`.
In the JSON written to the database, backslashes are doubled. Eight questions, each with four choices
and an `explanation`. No Fed rates, no macroeconomics, no market commentary: he said so plainly.
Full detail: `automation/daily-issue.md` and `docs/READER-PROFILE.md`.

## 10. The quiz and spaced review: rules that are easy to undo by accident

- Pass mark 70 percent, two attempts, then locked, with a logged emergency skip.
- **Right answers and explanations are withheld until the gate settles** (passed, or locked after
  two attempts). The server enforces this, not just the UI. After a failed first attempt the retry
  must not be answerable by copying the answers out.
- Only the **first** attempt schedules cards. Later attempts measure the retry, not memory.
- FSRS is configured with no learning steps, so a right answer comes back after about 2, 11, 46 and
  163 days, and a miss comes back the next day. (py-fsrs defaults to minute-scale steps, which made
  every card come due in minutes. That was a real bug.) A card is due if it falls before the end of
  the user's local day, so a card due at 9 am tomorrow counts as due tonight.
- Review is **practice only**, at most three cards, and never touches the gate or spends an attempt.
- The unlock lock (`ENFORCE_GATE`) is built and **off**. Turn it on after about a week of clean mornings.

## 11. What was and was not observed on 30 November

Observed, and how:

- **Backend**: 91 tests pass, ruff clean, the scheduler builds, both browser suites pass (run
  locally before each push today). CI green for commit `634f186` (backend, pages, ios).
- **Railway**: deployment `da923303` for `634f186` is `SUCCESS`; logs show startup complete and a
  passing health check. Earlier, 25 requests in an hour were all 2xx.
- **Today's issue (30 Nov)**, read back from Atlas after a manual re-run of the daily task: two
  articles (a `tech` piece on the KV cache and grouped-query attention, with one SVG diagram and 11
  terms; a `body` piece on the protein breakpoint, no terms), eight questions **each with an
  explanation**, four readings. The maths came through with single backslashes. I did **not** count
  the words exactly; article one reads at roughly the required length, but that is an estimate.
- **Scheduled tasks**: both renamed and their prompts updated; the stored prompts echo back
  identical to the repo copies apart from the first line, compared by reading, not by a diff tool.

Not observed (do not take these as working):

- The **new name** and **Read to me** on the live site and on a real phone. The tests stub the speech
  engine, so the button's logic is tested but nobody has heard it speak. iOS and Safari behave
  differently from Chrome; test on the phone.
- A **real morning end to end** with the unlock lock on, the alarm, and the breakfast block.
- **AlarmKit** on a device (ring length, the Read button, the safety alarm at 7:10, overlap behaviour).
- The **Fish voice by ear** (candidates in `docs/VOICE.md`).
- The **USCCB feed parser** is verified against live data only through the scheduled task's reads;
  the sandbox could not reach the feed itself.
- The **GitHub evidence source** for the evening check (no token set).
- The **22:27 evening task after the rename**. It ran successfully the night before, but not since
  its prompt changed. Check the first run's summary in Atlas.
- That the **Home Screen install** picked up the new name. iOS keeps the name from when the icon
  was added; delete and re-add it, and connect that window with the `/go/<API_TOKEN>` link
  (a Home Screen install has storage separate from Safari).

## 12. Open items, in the order I would do them

1. **Rotate the Atlas password and the Fish key** (section 5). Update Railway. Check `/health`.
2. **Open the `/go/<API_TOKEN>` link once** in each window you use. Take the token from Railway's
   Variables tab. Treat that link as a password: do not paste it into chats, commits or docs.
3. **Add a read-only GitHub token** (`GITHUB_USER`, `GITHUB_TOKEN`) so the evening check can count commits.
4. **Fix the USCCB host constant** in `backend/app/sources/usccb.py` (`www.usccb.org/bible/readings/rss/index.cfm`
   was noted as the right one; verify against the live feed before changing).
5. **Calendar read before the article is written** (my first pick from the research): the 05:37 task
   already reads Calendar for the day plan, so it can pitch the article to the day.
6. **Three answer choices instead of four** (research suggests it costs nothing and shortens the quiz).
7. **Pre-generate the Jarvis audio** during the 05:37 job so it plays instantly (needs a Railway volume).
8. **A backup off the free Atlas cluster.** Right now a cluster mishap loses every issue and every card.
9. **AlarmKit** (needs a Mac and Xcode). Until then the alarm is not real.
10. **Readings-source licensing choice**, **Todoist or Google Tasks**, **Outlook adapter**, push
    notifications (needs the paid Apple developer account), Keychain storage for the token in the iOS app.
11. Keep the in-process scheduler until a second instance is ever needed; then move the daily generation
    to its own cron service.

Everything under `docs/RESEARCH.md` is background for these, written on 28 November.

## 13. Names

The app is **First Fruits**. These keep their old names on purpose, because renaming them breaks
lookups and nobody sees them: Atlas cluster `Smart-Alarm`, database `smart_alarm`, Railway project
`wake-up`, the repo `Deli-oi/smart-alarm`, the iOS target and bundle id `SmartAlarm` /
`com.deli-oi.smartalarm`, the Python package `smart-alarm-backend`. The two scheduled prompts name the
cluster and database literally. `docs/DECISIONS.md` has the full reasoning.

## 14. Standing instructions from Eli

- **Find silent failures. Never report an unobserved result.** "I changed X; I have not verified it" is
  an acceptable sentence. "Should work" is not. This is in `CLAUDE.md` and it matters more than any other rule.
- **Security.** Real keys never go in the repo, a doc, a commit message or a chat. The `/go/<API_TOKEN>`
  link is a bookmark, not something to post. Automations never call destructive database operations,
  never send or reply to email, never delete or trash, never change or decline an invitation, never edit his files.
- **Privacy.** `docs/READER-PROFILE.md` records his level only, never health results or personal detail.
  It is committed to a repository; keep it that way.
- **House style.** Plain language in user-facing strings, comments and commit messages. No middle-dot
  meta strings, no tracked-out all-caps labels, no hype. Comments say why, not what. Every interactive
  element needs a visible focus state, a 44px minimum target, an accessible name and the shared press
  treatment (see `CLAUDE.md`).
- **How he likes to work.** Casual and direct. Honest evidence assessments over long option lists.
  When teaching, concrete worked examples with real numbers rather than abstract formulas. He tends
  to want a finished thing quickly rather than several rounds.
- **Commit trailer used in this repo** (Claude Code adds its own; keep one or the other):
  `Co-Authored-By: Claude <noreply@anthropic.com>`.

## 15. Traps, in one list

- A scripted string replacement that matches nothing exits 0. Use the Edit tool, or grep afterwards.
  For Python changes, import the thing you changed.
- Tests can pass while the backend cannot start (dependency overrides skip the lifespan).
  `tests/test_startup.py` exists for this. Add new jobs and routes to it.
- CI green is not Railway green. Check the deployment.
- A Home Screen install on iOS has storage separate from Safari. "Still shows a placeholder" with no
  requests in the Railway HTTP logs means that window was never connected.
- The app refuses to show sample content when a server is configured and a fetch fails; it shows a
  banner naming what failed. Do not reintroduce a silent fallback.
- `build.py` must run from `preview/`. Do not run it from the repo root.
- The hosted manifest and service worker are copied **last** in `build.py`. Leave them last.
- The scheduled task prompts contain the cluster and project ids literally. If the cluster is ever
  renamed or recreated, update both prompts and `automation/*.md`.
- Anything you seed or stub to make something demonstrable must be labelled as such in the data
  itself, and said so out loud.

## 16. Starting prompt for Claude Code

Paste this into Claude Code from the repo folder:

> Read `docs/HANDOVER.md`, `CLAUDE.md` and `docs/DECISIONS.md` in that order. Then run the backend
> tests and the ruff check and tell me what you saw, without changing anything. Do not use or ask
> for any secret; use `STORE=memory DEBUG=true API_TOKEN=testtok` for local work. When you finish a
> change, say which parts you verified and which you did not.
