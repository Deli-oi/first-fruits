# Development choices

Why the system is shaped the way it is. Read this before changing the daily flow: several of
these look like oversights until you know the reason. Newest first.

## Everything waits for the 10:30 run, to save usage

*28 November 2026.* The app can ask for the day log to be acted on early: "Send it to Claude now"
sets `process_requested` on the day's `day_log` document. **Nothing polls for that flag.** The
only thing that reads it is the 10:30 evening run, which honours it and then clears it.

The button marks the day's entries with a `sent_at` stamp and the app moves them below the
button under a tick, so handing over is visible. A tick means handed over, not acted on.

An on-demand run would need a scheduled task firing on a short cycle, and the floor for those is
hourly, which is 24 sessions a day against the account's usage. Eli decided to keep every update
on the single 10:30 run for now rather than spend that.

So the flag is best read as "he wanted this sooner", not as a trigger. If an agent later adds a
poller, update this entry and `docs/AUTOMATION.md` together, and say what the usage costs.

## Nothing in a scheduled run may wait for an approval

*28 November 2026.* This cost a morning before it was understood. A scheduled run has nobody
sitting there, so any call that asks for approval hangs until it times out, and the run then
reports **success** having written nothing. The 5:37 run on the 28th sat for thirteen minutes on
a `delete-many` and left the database untouched, and the evening run before it almost certainly
did the same.

Two rules, both in the task prompts:

- **No destructive database calls.** No delete-many, drop-collection or drop-database. To replace
  a document, `update-many` with `upsert: true` and `$set` the whole document. It creates when
  absent, overwrites when present, and needs no approval. Tested against the live database.
- **No fetching the web where the database already has it.** Visiting a site prompts too, and the
  prompt recurs on every run because each run is a fresh session, so granting it once in the app
  does not carry over. The backend now fetches the Mass readings at 5:05 and stores them, and the
  automation reads the `readings` collection. The WebFetch path survives only as a fallback, with
  an instruction to abandon it the moment it asks.

The tempting fix, granting the connector standing permission to delete, was rejected: an
unattended 5:37 run with delete rights over the only copy of the data is a worse trade than
simply not needing it.

## No sleep-stage detection, ever, on a phone

*28 November 2026.* The category's signature feature is an alarm that fires when it thinks you
are in light sleep. Consumer trackers agree with polysomnography on sleep stage only 50 to 86
percent of the time, and phone microphone methods are the weak end of that. A fixed 7:00 alarm
with the 7:10 safety behind it avoids the guesswork entirely. If this is ever revisited, it
should be on real wearable data, not a microphone.

## Consistency is the number on the home screen

*28 November 2026.* Day-to-day regularity of sleep and wake timing predicts mortality better
than sleep duration does, in 60,000 people with objective measurement. It is also the only thing
of that calibre this app can actually see, through the minute he starts each morning.

Shown as plain counts, never a score, and deliberately not a streak. Attrition in digital health
runs 50 to 80 percent, so the real risk is that he stops opening it, and a streak that breaks is
a reason to stop. `docs/RESEARCH.md` part two has the sources.

## Sixty seconds of breathing before the issue

*28 November 2026.* Tapping Morning Issue goes to a wake step first: stand up, curtains, sixty
seconds of paced breathing. Then the reading.

This is the only countermeasure in the literature with support inside the first few minutes of
waking; caffeine is better overall but its effect is delayed, and light is weaker than folklore
claims. It is skippable on purpose. A gate he resents is a gate he stops using, and the recall
gate is already the hard thing in this morning. `docs/RESEARCH.md` has the sources.

## The theme follows the phone

*28 November 2026.* A cream page at 7:00 in a dark bedroom is punishing, and the evidence that
morning screen light buys alertness is weak, so there is nothing to trade away by going dark. The
app now follows `prefers-color-scheme` rather than forcing either one: claret becomes a fill-only
colour on dark, where it has no contrast as text, and brass carries the interactive labels.

## The lock is built but switched off

*28 November 2026.* `ENFORCE_GATE` makes the recall gate real: with it on, `/day` and
`/tasks/today` answer 423 until the day's quiz is passed or a skip is on the record. It defaults
to **off**, and the app's own lock stays cosmetic until it is turned on.

The reason is asymmetry. A gate that fails open costs nothing much; a gate that falsely locks
costs a morning, and the morning flow has run exactly once. Turn it on in Railway once a week of
mornings has gone through cleanly.

## Early fish loading based on one step before

*28 November 2026.* Fish takes about three seconds to generate the rundown. Starting that when he
taps Play is three seconds of dead air, and the first version also let a second tap start a second
clip playing over the first.

The audio now starts loading **one step before the place it is needed**: rendering the second to
last recall question calls `earlyFishLoad()`, so the clip is in hand by the time the day opens.

The rule, if the flow changes: the trigger is *one step before the need*, not a fixed question
number. Add or remove a step and the call moves to whatever is now one step before Today. The
prefetch must stay silent, happen at most once a morning, and be free to fail; `speak()` falls back
to fetching normally, and waits on an in-flight prefetch rather than starting a second one.

The cost is one Fish generation on a morning where he reaches the end of recall and never taps
Play. That was accepted in exchange for the audio being instant when he does.

Implemented in `preview/template.html` under the comment of the same name, and covered by four
checks in `scripts/e2e_ui.py`.

## Fruits: the backend gets its own information, and may call Gemini

*30 November 2026. This supersedes "The backend never calls Claude" and "No calendar link and no
mail password" below, for fruits only. The issue and the 22:27 check still run the old way.*

Eli's direction: use tools and APIs the backend calls itself, not Claude connectors. Claude
connectors were a way to avoid paying for summaries while building, not the product, and a
scheduled Claude run could not be relied on (reports of connector calls failing unattended through
August 2026; see `reports/Fruit design unverified items.md`). The product is a personalized
service for very busy and older people, so it is per user from the start.

- A **fruit** is a per-user connector described by a manifest (`app/fruits/schema.py`). The
  backend runs each person's fruits at 05:40 and saves a briefing (`fruit_briefings`). It never
  touches the issue the Claude-account task writes at 05:37.
- Summaries and the Bible blurb come from **Gemini** behind one `Completer` function
  (`app/gemini.py`), with retry, backoff and a fallback model. Without `GEMINI_API_KEY` the briefing
  holds raw fruit output and says so. A free-tier key must never be used for real users: the free
  tier uses inputs to improve Google's products.
- **Morning runs are read-only, enforced by the runner**, not by hints. A write fruit is refused,
  logged and never called. A failing fruit becomes a recorded skip and the rest still run.
- Credentials: a data key per person, wrapped by `TOKEN_ENC_KEY`; deleting a person destroys
  their key, so a backup is unreadable. Every read is logged, and the log never holds a secret.
- People pick fruits from a catalog (`app/fruits/templates.py`). A request can change only the
  ask and the on/off switch; handler, mode and tools come from the template.
- Calendar links must be public https and are never followed to another address, so a pasted
  link cannot point the server at its own network. This checks the name once; a hostile DNS
  server could still change the answer between the check and the fetch.
- Gmail is read over IMAP with an app password, subjects only, for the first small group. The Gmail
  API's restricted scopes need a yearly security assessment (`reports/Multi user connector app
  risks.md`).

## Accounts sign in with an email and password

*1 December 2026. Hardened the same day after the research in `reports/Web app login design.md`.*
Every account uses the owner's server keys (Gemini, Fish); connections belong to the account that made them.

- **No per-person tokens.** A person's only credential is their password and the session it opens. A
  long-lived key in someone's hands bypasses the sign-in controls and is hard to revoke. The owner's own
  `API_TOKEN` stays as a Railway variable, because the GitHub Pages copy and the iOS app use it.
- **Every secret is a Railway variable**, including the owner's login (`OWNER_EMAIL`, `OWNER_PASSWORD`).
- **Argon2id, 15-character minimum, a leaked-password check, no composition rules.** The first version used
  scrypt below OWASP's minimum and a 10-character rule, which was below NIST's 15 for a password-only login.
- **Counts of wrong guesses are in the database**, not in memory, so a restart does not reset an attacker.
- **The cross-site request check** is on top of SameSite, because OWASP says SameSite alone is not enough.
- **CORS stays open (without credentials)** because the GitHub Pages copy is a different site that uses a
  bearer token. The research suggested removing it for a same-origin-only app; this app has a second front end.
- **The old `/go/<API_TOKEN>` link stays, switchable off** (`ENABLE_GO_LINK=false`). It puts a permanent
  credential in a web address, which the research called the worst case, but removing it would lock out the
  owner before they have a password.
- **Resets are owner-issued links**, because there is no email service yet. Email comes next: Railway blocks
  SMTP on its cheaper plans, so it would be an HTTPS email API.
- The owner's issue, quiz and voices are not multi-tenant, so any account that is not the owner is refused
  them (403), and the app shows such an account only the Fruits screen.

## The backend never calls Claude

*28 November 2026. Superseded for fruits by the entry above.* No `ANTHROPIC_API_KEY`. Scheduled tasks on Eli's own Claude account do the
reading and writing, through his connectors, and put documents straight into Atlas; the backend
only reads and grades. This was a cost decision and it shapes everything: the backend's own 6:00
issue job returns immediately when no key is set. See `docs/AUTOMATION.md`.

## The evening check creates, and never sends

*28 November 2026.* The evening run may create calendar events, Gmail drafts and tasks from the
day log. It may never send mail, reply, delete, decline an invitation or edit a file. A draft is
as far as it goes, and he sends it himself. Anything a note asks for beyond that is reported in
the summary and left undone.

## Two schedulers, in a fixed order

*28 November 2026.* The backend's own evening job runs at 22:20 and only marks tasks done; the
Claude-account automation runs at 22:27 and has the last word on the summary. The backend job
returns immediately when it has no source configured. Without that guard it overwrote the
automation's summary with an emptier one, which is exactly what happened on the first night.

## No calendar link and no mail password

*28 November 2026.* `ICS_URL` and the Gmail app password belong to an earlier design where the
backend read the calendar and inbox itself. The automation reads both through connectors instead.
The code paths still exist and are still tested, so a future deployment can turn them back on, but
they are not part of the running system.

---

## The service worker fetches network first

*28 November 2026.* The Home Screen install caches the page so it opens without a connection, but
network first with the cache as fallback, not the other way round. Cache first would keep serving
a stale app for days after a push, and this page changes far more often than it is opened.

## The issue is two articles, tech and body

*28 November 2026.* Eli: "i dont really care about fed rates and economic issues as much as
newest ai models, a variety of up and coming startups, and other tech news. the only thing i want
is tech news thatll help me get smarter, or an article thatll teach me how to do something."

So: article one is tech or how-to, at least 1,500 words, pitched at mechanism rather than
headline. Article two is nutrition or fitness in 300 to 500 words, because he asked for short.
The wildcard is gone and the macro article with it. `docs/READER-PROFILE.md` carries the brief
on what he already knows, and the task prompt repeats the essentials because a scheduled run is
standalone and cannot read the repository.

Both are pitched above his existing knowledge on purpose. The most common way this fails is
explaining something he has known for two years.

## Articles can carry a diagram

*28 November 2026.* An article may set an `svg` field, drawn when the subject is spatial,
sequential or architectural. The app sanitises it before rendering, because the content arrives
from the database and `innerHTML` with raw SVG is a script injection waiting to happen: tags are
whitelisted, every `on*` attribute and `javascript:` URL is stripped, and the end-to-end suite
feeds it a hostile SVG carrying an `onload`, a `<script>` and a `javascript:` href to prove all
three come out.

## Every issue is kept

*28 November 2026.* One document per day in `issues`, and nothing ever deletes them; the upsert
rule above makes that structural rather than a matter of care. `GET /issues` lists them newest
first and `GET /issue/{date}` reads one, behind an Archive screen in the app.

## Failures are shown, never papered over with samples

*28 November 2026.* He opened the app and saw a complete, plausible morning issue dated the
wrong day. The backend had been down for an hour and the app had quietly substituted its sample
content, which looks exactly like a working app showing stale news. That is worse than an error:
an error he can act on.

Now, whenever a server is configured and a section fails to load, a banner appears **on every
screen** naming which part failed and why, with a retry. The screens whose data failed refuse to
render samples at all and say so. Sample content is only ever shown when no server is configured,
which is the one case where it is honest.

## How three deploys failed while CI stayed green

*28 November 2026.* Worth writing down because the shape recurs.

`cache_readings` was referenced in the scheduler but never defined: the patch that was meant to
add the function matched nothing, made no change, and reported success. Every deploy after that
died on startup with `NameError`, Railway kept serving the previous build, and nothing said so.

It survived CI because the tests exercise routes through dependency overrides and **never run the
lifespan**, which is the only place the scheduler is built. And I was reading GitHub Actions,
which was green, instead of the Railway deployment, which was not. Green CI is not a deployed app.

Three gates now close it:
- `ruff check --select F,E9` runs first in CI. It found the `NameError` in a second, and then
  found a second one in the fix for it.
- A test builds the scheduler and resolves every job's callable, imports every module in the
  package, and asserts that every route the app calls still exists.
- CI imports the app and builds the scheduler as an explicit step, so a startup failure is a
  red build rather than a silent rollback.

**Check Railway, not just GitHub, after any push that touches the backend.**

## The backend serves the app, and one link signs a window in

*28 November 2026.* Eli, after connecting by hand for the third time: "Can't you just please
link it in the backend this is so annoying." He was right.

The backend now serves the app at `/` from `backend/app/static/index.html`, a build of the same
template with one flag set. On that origin the page takes its data from relative paths and a
cookie, so there is no address to type, no token to paste, no CORS, and nothing to keep in sync
between a Safari tab and a Home Screen install.

`GET /go/<api_token>` sets an httpOnly cookie for a year and redirects to the app. That is the
one link: open it once in any window and that window is set up. Whoever holds the link holds the
data, exactly like the bearer token it carries, so it is a bookmark and not something to post.
A wrong key is a 404 that says nothing about why.

The cookie is Secure only when the request is https, or local development breaks invisibly while
the browser drops it. The bearer token still works, because the GitHub Pages copy is a different
origin and still needs an address and a token.

The hosted page is generated and committed, since the Railway build only uploads `backend/`, and
CI rebuilds it and fails on a diff so it cannot drift from the template.

## Maths is LaTeX, rendered to MathML

Articles, the readings paraphrase and the quiz questions take LaTeX: `$...$` inline, `$$...$$` as
a block. It renders through KaTeX 0.19.1, vendored into `preview/assets/` and committed, and
configured with `output:'mathml'`.

MathML rather than KaTeX's usual HTML output, because the HTML renderer needs a 23 KB stylesheet
and sixty-odd font files, all of which would have to be served from two origins and cached by the
service worker. The MathML path needs none of them: the browser draws it. That is one file to
serve instead of a directory, which matters more here than the typographic edge the HTML renderer
has.

Three choices inside it that are easy to get wrong later:

- A malformed expression renders as its own visible source in a `code.tex` span, rather than
  throwing or rendering nothing. Maths that silently vanishes is the same failure as an app
  silently showing sample content, and it is the one this project keeps relearning.
- `\$` prints a dollar sign and cannot open an expression. Without this, "costs \$40 ... ratio is
  $3/4$" treats everything between the two dollars as maths and swallows the sentence. The regex
  matches the escape first, before either maths alternative gets a chance.
- Inline maths may not cross a newline or contain a dollar sign. That keeps a single stray `$` in
  prose from eating the rest of the paragraph looking for a partner.

`trust` is left off, so `\href{javascript:...}` renders as ordinary text with no link. An article
body is written by an automated morning run, so it is not trusted input, any more than the SVG
field is.

Two render paths carry maths and both are tested: the live and sample path, where `body` is an
array of paragraphs, and the archive, which renders the raw server document where `body` is still
one string split on blank lines. The first version of that test only covered the array path and
passed while the string path was unverified.

## Terms are defined before the article, as their own field

Eli asked for "a definitions and abbreviations step before the article so I can know all of the
terms first". Article one carries a `terms` list of `{term, short}`, rendered above the body as an
open `<details>` block headed "Terms first (n)".

Why a field and not a paragraph of the body: a paragraph is invisible to any check, so an article
that quietly skipped its definitions would read as if nothing were missing. As a field it can be
tested, and the morning run's skip-guard now requires article one to have a non-empty terms list
before it will treat an existing issue as good. Without that third condition, every issue written
before this change would have passed the guard and he would never have seen the block.

Collapsible, open by default: the point is to read them first, but once a term is known, scrolling
past the same definition every morning is friction. The `<summary>` is a real control, so it joins
the shared press treatment and gets a 44px target and a focus ring, rather than being the one dead
thing on the page. `scripts/e2e_ui.py` presses it alongside the others.

The terms do not count toward the 1,800-word length check. They are not article substance, and
counting them would let a thin article pass on the strength of its glossary.

## The quiz shows the right answer, and earlier days come back

Both changes come from the reevaluation in `reports/Wake Up project reevaluation.md`. Effect
sizes below are that report's reading of the cited meta-analyses (Rowland 2014, Yang 2021,
Cepeda 2008), not something measured here; with one reader there is nothing to measure.

**Feedback is withheld until the gate settles.** After a failed first attempt the app says only
the score and that the right answers will appear once it is settled. The server enforces it:
`/quiz/submit` returns `review` only on "unlocked" or "locked", never on "retry". Showing the
answers after attempt one would make attempt two a copy of attempt one. The research found
feedback timing makes no difference to learning (ManyClasses-1, 38 classes), so waiting costs
nothing. The phone also still cannot read an answer before submitting: `/quiz/today` and
`/quiz/review` carry no answers, the same rule `PublicQuestion` was written for.

**Explanations are optional on the model and required by the morning brief.** `Question.explanation`
defaults to empty so every issue already in Atlas still loads. The app shows the right answer
either way and shows a reason only when one was written; it never invents one. The brief's
skip-guard now requires every question to have an explanation, for the same reason it requires
terms: without it, an issue written before the field existed would count as good and the change
would never appear.

**The FSRS scheduler was configured for a different app.** py-fsrs defaults to learning steps of
1 and 10 minutes. Measured against the installed version, a correct first answer came due in
about 14 minutes and a wrong one in about 1, and because this app reviews a card at most once a
day, a card could never leave that state. Nothing ever read the due date either. The scheduler now
has no learning or relearning steps and fuzzing off: a right answer comes due after 2, 11, 46 and
163 days, a wrong one after 1. A card created under the old settings loads and moves to the
day-scale ladder on its next review (tested).

**Only the first attempt schedules the cards.** By the second attempt he has been told his score
and has seen the same questions, so those answers measure the retry, not memory. Counting them
would also review every card twice in one sitting.

**A card due today is due today.** The test is "before the start of tomorrow in his time zone",
not "before now". A card first reviewed at 07:05 and due in two days is due at 07:05 two days
later, and the quiz opens at 07:03, so comparing to now would miss it by two minutes every time.

**Review is practice and never touches the gate.** Up to three earlier questions, most overdue
first, shown after the day opens. Failing one cannot lock the day or spend an attempt, because the
commitment-device research is consistent that a punished miss tends to end in abandonment of the
whole system. The cap of three means a backlog after missed days drains gently instead of arriving
as a wall. A card whose issue or question no longer exists is skipped, not fatal. A double submit
reviews a card once: the first moves its due date into the future and the second finds nothing due.

**Review is the primary button, Open Today the secondary, when something is due.** That is a
judgment call and easy to flip: `reviewBlock()` returns `primary`, and the Open Today button takes
`ghost` when it is true. If the review starts to feel like a toll, swap them.

**Empty and failed are different on screen.** "No earlier questions are due today" and "Could not
load earlier questions: ..." are separate lines, so a broken fetch never looks like a quiet day.

**The floating Note button used to sit over the last control on a long screen.** The first long
screens in the app (a locked recall with eight misses) put it over the right end of "Emergency
skip". Page content now ends 88px up instead of 32px, and the suite measures the overlap.

## The live prompt and automation/daily-issue.md are two copies

The scheduled task holds its own copy of the brief. It is this file with the line breaks inside
paragraphs removed, and nothing checks that they match. They had drifted: the file's skip-guard
and final report lagged the live task's, and the live task had a sentence about maths that the file
lacked. When you change one, change both, and read the task's prompt back after updating it.

# Wanted next

Not built. Recorded so the shape is not lost.

## Route tasks to the right worker

When a note names something that another system should do, hand it to that system instead of
making a task for him. Booking a flight or a reservation is the clearest case. The routing targets
Eli has in mind are the agents he already runs, local models, and muse agents.

This needs three things that do not exist yet: a way to tell from a note which worker should take
it, a record of which workers are reachable and what each one is allowed to do, and a result that
comes back into the day's record so the evening summary can say what was actually done. Until
then, every such note becomes a task on tomorrow's list.

## The app is called First Fruits; some old names stay on purpose

Everything a person sees says First Fruits: the page title, the Home Screen name, the install
manifest, the iOS title bar, the API title, and both scheduled tasks (name and prompt). Three
kinds of old name were left alone, because renaming them breaks something and gains nothing
visible:

- **Identifiers the running system looks up.** The Atlas cluster `Smart-Alarm`, the database
  `smart_alarm`, the Railway project `wake-up`, the repo `Deli-oi/smart-alarm`, the iOS target
  and bundle id `SmartAlarm` / `com.deli-oi.smartalarm`, and the Python package name. The two
  scheduled prompts name the cluster and database literally, so renaming either one means
  changing the prompts and the environment variables in the same minute.
- **Research notes** in `docs/RESEARCH.md`, which describe what was true when they were written.
- **The word "wake-up" as a plain description** (a wake-up alarm), which is not a name.

`preview/build.py` used to copy the manifest and service worker into the backend's static folder
before it generated them, so the hosted copy was always one build behind. They are copied last now.
