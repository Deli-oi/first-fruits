# Fruits: plan

Status: Phase 2 (build) on 30 Nov 2026. Iterations 1 to 6 built and deployed; see "Build status" at the end.
Working on `main` (single developer). Not coursework.

## 0. Decisions from Eli (30 Nov 2026) that supersede anything below

1. **Engineering conventions agreed:** one settings file, one schema module, one job per module, resumable
   steps, and guards that fail loudly (with a test that injects the bug).
2. **What a fruit is, in Eli's words:** a connector, or anything we want to focus on, so the app can track
   our goals and where they stand. It is set up **per user**.
3. **Tools and APIs, not Claude connectors.** The backend gets all its information through APIs and tools it
   calls itself. Claude connectors were a cost-saving trick during development, not the product.
   "We want work now, not work later." This **replaces**:
   - the rule "the backend never calls an AI API" (old requirement S2), and
   - the plan to route morning fruits through Claude's scheduled tasks (old R1 and iteration 3).
   An LLM API (Gemini by default, pluggable) does the summaries and blurbs. Claude Code stays a
   development tool and an optional path, not a dependency.
4. **Paid later.** A paid Gemini key comes when the product is sold. In development use the free tier with
   retry and a fallback model, and keep summarization behind one small interface so it can be swapped.
5. **Product direction:** sell it as a personalizable service Eli helps people set up, aimed at very busy
   people and older people who need help organizing the many accounts they have. So multi-user is part of
   the design from the start, not a later add-on, and a hosted setup flow matters more than a marketplace.
6. Pushing the plan, closing the test server: done by Claude. Rotating the Gemini key: Eli's task.

**What this changes:** per-user credentials and OAuth move into the MVP (iteration order below); the evening
write flow still needs approval; the earlier research on Claude's unattended-approval behavior is now
background, not a blocker. New risks: Google's verification requirements for apps that read Gmail and
Calendar for other people (not researched yet), handling other people's data (privacy and consent), and the
cost of an LLM call per user per day. All three need research before the build reaches them.

## 1. Problem and vision

**Problem.** First Fruits builds the issue and the day plan from a fixed set of sources that are wired
in by hand (`backend/app/sources/`: Gmail, Calendar, Drive, GitHub, USCCB). When the day changes, or a
new source is wanted, the code has to change.

**Vision.** A **fruit** is our word for a connector. Each fruit pulls from one source and carries a
plain-text ask that says how its output is used and formatted. Every fruit feeds the same three
places: the daily issue, the day plan, and the tasks. The issue is pitched to what you are doing
today, and the tasks line up with the day.

**Stakeholders.** Eli, now. Other people later, which is when credentials and permissions matter more.

### Fruits for now

- **Bible fruit (custom).** A script fetches the day's Mass reading (the USCCB code already does this).
  The 05:37 scheduled task then writes a short AI blurb on how to apply it today. The script only
  fetches; the AI part stays in the scheduled task, as it is now.
- **Existing sources as fruits:** Gmail, Calendar, Drive, GitHub, moved onto the fruit shape.
- **Coursework fruit (stub).** Placeholder for an LMS connector or an export of assignment due dates.
  Marked unbuilt. No design work yet.

### Constraints that carry over

- The backend never calls an AI API. Claude Code and Eli's Claude account do the thinking now; a
  Gemini API key that calls fruits itself comes later. A fruit definition must not depend on
  Claude-only features.
- The 05:37 scheduled run cannot answer a permission prompt. So fruits it reads are **read-only**, and
  a failing fruit is skipped and recorded, never allowed to stop the run.
- The end-of-day voice notes may need permission to write, for example to Calendar. That is allowed,
  but only in the evening flow and only with approval.

### Not doing (for now)

- No marketplace.
- No fruit that sends, deletes or edits anything in the morning flow. Writes are limited to the
  evening voice-note flow above, with approval.
- No backend call to Claude.

### Future (wanted, not scheduled)

- A fruit marketplace.
- Other people's fruits, with per-user credentials.
- Gemini API key calling fruits directly.
- A real coursework fruit (LMS connector or due-date export).

## 2. Research

Done 30 Nov 2026. Full report: `reports/Fruit connector design research.md`. Notes behind it are in
`research_notes/Fruit connector design research/`. Reuse options are in `references/open-source.md`.

**Why build this anyway**
- No platform studied (n8n, ChatGPT, Claude, MCP) has a per-connector field for how its output is used
  and formatted. The plain-text `ask` on each fruit is ours to own, and it is cheap: the backend stores
  and returns it.
- All four agree on the rest: tools with typed inputs, advisory read-only hints, and credentials stored
  apart from the connector definition. So a fruit should copy MCP's shape and n8n's separate, testable
  credential type.
- MCP hints are advisory by the spec's own wording. The 05:37 read-only guarantee has to come from our
  runner (load only `mode: read` fruits, read-only scopes), not from labels.
- A manifest in MCP shape plus a small backend loop works for Claude now and a Gemini API key later,
  without relying on the Gemini SDK's experimental MCP helper.

**Follow-up research (30 Nov 2026):** `reports/Fruit design unverified items.md`. Core finding: the
design must not depend on Claude's approvals, annotations or server `instructions`.
- Morning runs load only `mode: read` fruits, read tools on "Always allow", write tools "Blocked". The
  prompt starts with a preflight that stops with "CONNECTOR UNAVAILABLE" if a tool is missing. A direct
  REST fallback from the backend avoids Claude's approval layer. Scheduled-task connector failures were
  still being reported in August 2026; October and November state unknown.
- The `ask` stays a field in our own manifest, passed by the runner to whichever model thinks.
- Gemini: no declaration cap found (advice: 10 to 20 active), names up to 128 chars (use snake_case), pin
  an explicit model id (2.5 names reroute on 2026-12-01), replay the model's full `Content` for thought
  signatures.
- MCP SDK: `mcp>=2,<3`, `MCPServer` replaces `FastMCP`, assume Python 3.11+.

**Live tests still needed (before relying on any of the above), in order of value:**
1. One cloud scheduled task against one read-only connector on "Always allow", then with one tool on
   "Needs approval". Use Run now and read the transcript.
2. A schema with `$ref` or `oneOf` sent to Gemini through both schema fields, plus a two-step tool loop on
   a Gemini 3 model.
3. `pip install mcp==2.3.0` on Python 3.10 to settle the version floor.
4. A one-tool MCP server mounted in FastAPI with static-token auth, added as a Claude custom connector.

## 2b. Live test results (30 Nov 2026)

Scratch code lived outside the repo. Only these notes are committed.

| # | Test | Result | Evidence |
|---|---|---|---|
| 1 | Scheduled Claude task calling connectors with nobody present | **Partly confirmed.** The real 05:37 run on 30 Nov (session `cse_01E8mj53PGPXuW6AmuMTU7Dy`) called MongoDB Atlas `find` and `update-many`, Calendar `list_events` and Gmail `search_threads` with no approval prompt and finished with success. Write tools (`create_event`, `delete_event`) were also attached to that run. **Not tested:** a tool set to "Needs approval", because connector permissions cannot be changed from here | Run log read through `RemoteTrigger get_run_log` |
| 2 | Gemini schemas and tool loop (`gemini-3.5-flash`, `gemini-3.6-flash`, google-genai 3.6.1) | **Confirmed.** `parameters_json_schema` accepted `$ref`, `$defs`, `additionalProperties` and `oneOf`. The typed `parameters` field rejected `$ref` and `oneOf` inside the SDK before any request. A two-step tool loop worked when the model's full `Content` was replayed. Stripping the thought signature gave `400 INVALID_ARGUMENT: Function call is missing a thought_signature`. `mode=ANY` with `allowed_function_names` forced the allowed call. Seen along the way: `gemini-3.8-flash` returned 503 (high demand), one `gemini-3.5-flash` call returned 503, and `gemini-3.6-flash` returned 429 (quota) after a handful of calls on this key | Run output, this session |
| 3 | `pip install mcp==2.3.0` on Python 3.10 | **Installs and imports on 3.10.11.** The server code was not run on 3.10, so the true floor is unproven. Keep 3.11+ as the project floor | Install log |
| 4 | One-tool MCP server mounted in FastAPI, static-token auth | **Confirmed locally.** `MCPServer` with `streamable_http_app()` mounted at `/`, lifespan entering `session_manager.run()`, own `/health` route kept working. No token returned 401. A static `TokenVerifier` accepted the token and the tool call returned. `issuer_url` accepted a localhost placeholder. Annotations take a `ToolAnnotations` object (`read_only_hint=True`). **Not tested:** adding it as a Claude custom connector (needs a public HTTPS URL), and reading the server `instructions` back from the client | Run output, this session |

Notes from the tests: a free-tier Gemini key hits 429 quickly, so the loop needs retry with backoff and a
fallback model, and model ids must be pinned. The Gemini key was pasted into chat, so rotate it.

## 3. Risks

| # | Risk | Impact if unmitigated | Mitigation |
|---|---|---|---|
| R1 | A Claude connector fails or hangs in the unattended 05:37 run (bug reports through Aug 2026) | Issue not written, run still reports success | Read-only fruits only, preflight tool check, record skipped fruits in the issue, backend REST fallback for must-have fruits (Bible readings already work this way) |
| R2 | A fruit's `ask` is edited into something that asks for writes or leaks data | Unwanted action or leak | The runner enforces `mode` and an allow-list itself; the `ask` never grants permission |
| R3 | Secrets in manifests or chat | Account or data exposure | Manifests hold only `secret_ref`; credentials live encrypted in `connections`; rotate keys already pasted in chat (Gemini; per the handover also Atlas and Fish) |
| R4 | Scope creep into a marketplace or multi-user system | Never ships | MVP is single-user; marketplace and other users are listed as future |
| R5 | Gemini free-tier quota (429) and demand spikes (503) | The later Gemini path is unreliable | Retry with backoff, fallback model, pinned model ids; decide on a paid tier when that path is built |
| R6 | MCP SDK 2.x churn | Rework | Pin `mcp>=2,<3`; keep the manifest independent of the SDK so only a thin server wrapper changes |
| R7 | Too many fruits make the 05:37 prompt long and the run slow or flaky | Issue quality drops, timeouts | Cap fruits per run, one summary per fruit, skip on timeout |
| R8 | Personal data from Gmail and Calendar leaks into the issue or logs | Privacy | Keep only what matching needs (subject, id, time); never log message bodies; the `docs/READER-PROFILE.md` rule stays |
| R9 | The Bible blurb drifts into doctrinal claims written by AI | Trust | The blurb is labelled AI-written, applies the reading to the day, and quotes the reading from the source |
| R10 | One developer, semester load | Half-built feature | Timeboxed iterations; drop scope before time |

### 3b. Research on the three new risks (30 Nov 2026)

Full report: `reports/Multi user connector app risks.md` (notes in `research_notes/Multi user connector app risks/`).
Many facts there are vendor claims or search summaries and are labelled as such. Not legal advice.

**Google verification.** `gmail.readonly` and `gmail.metadata` are restricted: a hosted app that stores or relays
Gmail data needs a yearly third-party security assessment (CASA). Cost is unpublished and sources conflict
(about $540 to $1,000 up to $15,000 to $75,000). Calendar scopes are very likely only "sensitive"
(verification, no assessment), but Google does not label them, so check the Cloud Console. An unverified app is
capped at 100 users for life; Testing mode expires tokens after 7 days.
**Decision input:** start with Calendar OAuth plus a Gmail forwarding filter set up with each user (or an iCal
link), and avoid restricted Gmail scopes until there is revenue. A shared-app vendor (Unipile, about $55 to
$270 a month) is the fallback if full inbox access is needed.

**Other people's data.** Use the billed Gemini tier, never the free tier, for real users (free-tier data is used
to improve Google products). Per-user envelope encryption of tokens (MongoDB client-side encryption with
`keyAltNames`), an append-only audit log, and a revoke-and-delete flow that destroys the user's key. Written
consent and authorization for every client, with the user signing in at Google themselves; the helper never sees
a password or holds a token. Plain-language consent and a visible activity page for older users; avoid any
remote-access style setup, which looks like a tech-support scam. **A lawyer is needed** for the privacy policy,
terms, authorization wording (Stored Communications Act and CFAA questions), any health-organization or EU/UK
client, whether Google's "small group you know personally" exemption can cover a paid service, entity choice,
insurance and breach-notification rules.

**Cost.** About $0.15 to $0.90 per user per month in LLM cost on assumed token counts (Flash-Lite versus
`gemini-3.8-flash`); `3.6` and `3.8` Flash prices double on 2027-01-01. Break-even is about 11 paying users at
$10 a month if the security assessment is avoided (assumed $95 a month fixed cost), about 46 if a $4,500
assessment were required. Comparable products charge roughly $16 to $50 a month (assistants) and $15 to $65
(senior services). Generate the shared Bible reading and article once a day for everyone.

**Unknowns still open:** the real assessment quote, paid Gemini abuse-log retention and DPA coverage, which
Calendar scope Google labels as sensitive, and the CCPA and state thresholds.

## 4. Personas and scenarios

**Persona A: Eli, today.** Student and developer, one phone, wakes at 7:00. Wants the morning issue pitched to
his day and tasks that match it. Writes a one-line ask per source ("only exams and meetings, three bullets").

**Persona B: a friend, later.** Wants the same app with their own Calendar and reading plan. Does not write
code; adds a fruit from a list and edits its ask.

**Scenario 1: an ordinary morning (Eli).**
1. 05:05 the backend fetches the Mass reading (Bible fruit).
2. 05:37 the scheduled task loads the read-only fruits (Bible, Calendar, Gmail, GitHub) and runs a preflight; all respond.
3. It applies each fruit's `ask` (Calendar: "three bullets: time, title, travel risk") and writes the issue,
   the Bible blurb, the day plan and tasks to Atlas. Article one is pitched to today's lab exam.
4. 07:00 the app shows the issue; he reads and passes the quiz.
5. The system shows answers and schedules reviews.

**Scenario 2: a fruit fails (Eli).**
1. Calendar fails at 05:37 with a connector error.
2. The run records `{fruit: calendar, status: skipped, reason}`, writes the rest, and the issue carries a one-line note.
3. 07:00 the app shows the note; he fixes it after breakfast. Nothing blocked the morning.

**Scenario 3: an evening voice note (Eli).**
1. 22:27 he says "move the dentist to Thursday 3 pm".
2. The evening task proposes a Calendar change in an interactive step; he approves and the write runs. Without approval nothing is written.

## 5. User stories (INVEST; size S, M, L)

**Epic A: define and run fruits**
- A1 (M) As Eli, I want a fruit defined by a manifest file so that I can add a source without changing backend code. *Test: add a manifest, run the runner, the fruit appears in the output.*
- A2 (S) As Eli, I want each fruit to carry a plain-text ask so that I control how its output is used. *Test: change the ask, the next run's output follows it.*
- A3 (M) As Eli, I want the morning run to load only read fruits so that nothing can write at 05:37. *Test: a write-mode fruit is not loaded; an injected one makes the guard fail loudly.*
- A4 (S) As Eli, I want a failing fruit skipped and recorded so that the morning still works. *Test: force one fruit to raise; the run finishes and lists it as skipped.*
- A5 (S) As Eli, I want a preflight that lists missing tools so that failures are visible. *Test: remove a connector; that fruit stops with "CONNECTOR UNAVAILABLE".*

**Epic B: the Bible fruit**
- B1 (S) As Eli, I want the day's reading fetched by script so that it needs no AI. *Test: the USCCB fetch returns today's sections.*
- B2 (M) As Eli, I want a short AI blurb on applying the reading today so that the issue links it to my day. *Test: blurb present, under a word cap, labelled AI-written.*

**Epic C: fruits shape the day**
- C1 (M) As Eli, I want the issue pitched to today's calendar so that it is relevant. *Test: with a seeded calendar, the issue names the day's context.*
- C2 (M) As Eli, I want carried-over tasks aligned with the day plan so that tasks match the day. *Test: tasks reference events in the plan.*

**Epic D: security and storage**
- D1 (M) As Eli, I want credentials stored encrypted and outside the manifest so that a leaked manifest leaks nothing. *Test: the manifest holds only `secret_ref`; a vault round trip passes.*
- D2 (S) As Eli, I want `user_id` on every connection so that other people can be added later. *Test: the schema requires it.*

**Epic E: later, not MVP.** E1 (L) Gemini loop calls fruits directly. E2 (L) Evening write fruits with approval. E3 (L) Marketplace. E4 (M) Coursework fruit (LMS or due-date export; stub only now).

## 6. Use cases (essential form)

**UC1 Run morning fruits.** Actor: the scheduler at 05:37. Goal: gather fruit output for the issue.
Main: load manifests, drop non-read, preflight each, call each with a timeout, collect output, hand it to the issue writer.
Failures: connector missing, timeout, auth error, malformed output. Each becomes a recorded skip, never a stop.

**UC2 Add a fruit.** Actor: Eli. Main: write the manifest, set `secret_ref`, run the credential test, enable.
Failures: the test request fails (the fruit stays disabled) or the secret is missing.

**UC3 Edit a fruit's ask.** Actor: Eli. Main: change the text; the next run uses it. Failure: the ask exceeds the length cap and is rejected.

**UC4 Write the Bible blurb.** Actor: the scheduled task. Main: read the day's reading, write a short AI blurb tied to the day plan, label it AI-written. Failure: reading missing, so skip the blurb and say so.

**UC5 Evening write with approval.** Actor: Eli, evening task. Main: propose the change, wait for approval in an interactive session, write. Failure: no approval, so nothing is written.

## 7. Requirements (FURPS+, MoSCoW)

| ID | Requirement | Priority | Measure |
|---|---|---|---|
| F1 | A fruit is defined by a manifest (name, description, mode, auth ref, tools, ask, on_error) | Must | Schema validation passes |
| F2 | The morning runner loads only `mode: read` fruits and `read_only` tools | Must | Injection test fails loudly |
| F3 | A failing fruit is skipped and recorded; the run continues | Must | Forced-failure test |
| F4 | Bible fruit: fetch by script plus AI blurb | Must | Blurb present daily |
| F5 | Preflight tool check | Must | Missing tool detected |
| F6 | Calendar and Gmail as read fruits | Should | Output appears in the issue |
| F7 | Credentials encrypted, referenced by `secret_ref`, `user_id` on connections | Must | No secret in a manifest or git |
| F8 | Gemini loop calling fruits | Could | Two-step loop (already proven in test 2) |
| F9 | Evening write fruits with approval | Could | Approval-gate test |
| F10 | Marketplace, other users, coursework fruit | Won't (now) | Listed as future |
| U1 | Eli edits a fruit's ask as plain text | Must | One file edit |
| R1 | A fruit failure never blocks the morning issue | Must | Scenario 2 |
| P1 | Fruit collection finishes within 60 s | Should | Timer in the run log |
| S1 | No fruit can send, delete or edit in the morning flow | Must | Allow-list test |
| S2 | No backend call to an AI API | Must | Grep and test |
| +1 | Python 3.11+, `mcp>=2,<3` and google-genai pinned | Should | Lockfile |

**MVP = the Musts:** F1, F2, F3, F4, F5, F7, U1, R1, S1, S2.

## 8. Mockup

Text sketch, walked against stories A1 to D2.

```
FRUITS                                       (settings screen, phone)
+--------------------------------------------+
| Bible        read  ON   [edit ask]         |
|  Ask: "Reading text + 3-line blurb on      |
|        applying it to my day"              |
| Calendar     read  ON   [edit ask]         |
|  Ask: "3 bullets: time, title, travel"     |
| Gmail        read  ON   [edit ask]         |
| GitHub       read  OFF  (no token)         |
| Coursework   stub  --   (not built)        |
|  [ + Add fruit ]   (later: marketplace)    |
+--------------------------------------------+
Issue footer: "Skipped this morning: Gmail (timeout)"
```

Walk-through: A1 and A2 (rows and ask), A3 (mode column; write fruits do not appear in the morning list),
A4 and A5 (the skipped line), B (Bible row), D2 (hidden; `user_id` is not shown). Gap found: where the
evening write approval lives is not on this screen. It belongs to the evening flow and stays out of the MVP.

## 9. Tech stack

See `references/tech-stack.md`. Library choices and licenses are in `references/open-source.md`.

## 10. Diagrams

`diagrams/high-level.md` and `diagrams/low-level.md`. FigJam boards for the user flow and connectors:
`figma.com/board/1IrWochUNbaovxcekcKCAJ`.

## 11. Work breakdown and iterations

**Revised 30 Nov per section 0.** The table below is the original order. Use this order instead:
1 manifest and runner (per user), 2 Bible fruit with the blurb through the Gemini interface (retry,
fallback model), 3 credentials and OAuth per user (Google first, after the verification research), 4 Calendar and
Gmail fruits through their own APIs, 5 day alignment, 6 setup flow for a new user, 7 harden and document.
The requirement S2 (no backend AI call) is **withdrawn**; R1 and the "REST fallback" idea become the main design.

Scope flexes by MoSCoW; time does not.

| Iter | Goal | Work packages | Done when |
|---|---|---|---|
| 0 | Spike the risky parts | Done: Gemini, MCP mount, scheduled-run log. Left: the "Needs approval" test, the Claude custom connector test | Section 2b |
| 1 | Manifest and runner | `app/fruits/schema.py` (the one schema), loader, read-only guard, per-fruit timeout and skip record; unit tests plus the guard-injection test | A1, A3, A4 pass |
| 2 | Bible fruit | Put the USCCB fetch behind the fruit shape; add the blurb and its `ask`; update `automation/daily-issue.md` and the live prompt together | B1, B2, A2 pass |
| 3 | Calendar and Gmail as fruits | Read fruits through Claude connectors with preflight; decide on the REST fallback | A5, C1 pass |
| 4 | Credentials | `connections` collection, vault reuse, `secret_ref`, credential test request | D1, D2 pass |
| 5 | Day alignment | Tasks aligned to the plan; issue pitched to the day | C2 passes |
| 6 | Harden and document | End-to-end fixture test, startup test, structure audit, README | Phase 3 checks |
| Later | Gemini loop, evening writes, marketplace, other users, coursework fruit | See section 1, "Future" | Not scheduled |

## Gate checklist (Phase 1 to Phase 2)

- [x] Vision incl. non-goals and viability (viability is thin: personal project, no revenue case)
- [x] Risks listed (section 3)
- [x] Scenarios (section 4, three given)
- [x] Stories with acceptance tests (section 5)
- [x] Core use cases (section 6)
- [x] Prioritized requirements, MVP defined (section 7)
- [x] Mockup walked against stories (section 8)
- [x] `references/open-source.md` and `references/tech-stack.md` filled in
- [x] High-level and low-level Mermaid flowcharts written (checked against the use cases once, by me)
- [x] WBS and iteration plan (section 11)
- [x] Engineering conventions agreed (Eli, 30 Nov)
- [x] Planning docs committed and pushed
- [x] Idea restated by Eli (section 0, item 2). It is shorter than a full design recap; the details in
      sections 1 to 11 were not recited back, so treat the oral-defense check as passed lightly.

**Status:** Gate passed on 30 Nov. Section 0 changes the plan: it needs the revised iteration order in
section 11 and three research items (Google verification, other people's data, LLM cost per user) before
those parts are built. No implementation code has been written.

## Build status (30 Nov 2026, end of the first build session)

Deployed to Railway, with CI and the deployment itself checked each time (commits `b98a1bd`, `34103bf`,
`8a424f0`, `44575a3`, and the Fruits screen after them).

| Iteration | What | Evidence |
|---|---|---|
| 1 Manifest and runner | `app/fruits/schema.py`, `loader.py`, `runner.py`; write fruits refused, failures skipped | tests incl. guard injection; live |
| 2 Bible fruit and blurb | USCCB handler, `app/gemini.py` (retry, fallback model), compose by ask, 05:40 job, `/fruits/today` | tests; a real run against the USCCB feed and the Gemini API produced an AI-written blurb; deployment logs show startup complete |
| 3 Credentials | per-person envelope encryption, access log, delete destroys the key | tests incl. backup-unreadable; collections and indexes confirmed on Atlas |
| 4 Calendar and Gmail fruits | Google Calendar (PKCE, read-only), private calendar link, Gmail subjects over IMAP | tests with the network faked; **not run against real accounts** |
| 5 Day alignment | a short note on how open tasks fit the day | tests with a fake model |
| 6 Accounts and setup | per-person tokens (hashed), catalog, per-person fruits, private-address guard, Fruits screen | tests; Fruits screen end to end in a browser (`scripts/e2e_fruits.py`), full UI suite passed locally |
| 7 Harden and document | `docs/FRUITS.md`, `docs/DECISIONS.md` entry | this file |

**Changed from the plan:** requirement S2 (no backend AI call) is withdrawn; `Needs approval` was never
tested; Claude connectors are not used by fruits.

**Not done or not verified** (also in `docs/FRUITS.md`): a real 05:40 morning on Railway; Google sign-in, IMAP and
calendar links with real accounts; `GEMINI_API_KEY`, Google OAuth variables not set in Railway; the app's other
screens still read the owner's issue only, so a person with their own token sees only the Fruits screen
working; no per-person sign-in link; no helper setup screen; per-person tasks; Google verification; legal documents.
