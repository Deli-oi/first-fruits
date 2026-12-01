import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import recall
from .briefing import build_briefing
from .config import get_settings
from .daylog import day_log_markdown
from .db import close_client, ensure_indexes, get_db
from .fruits import google_oauth
from .fruits.connections import ConnectionError_, ConnectionVault
from .fruits.store import InMemoryFruitStore, MongoFruitStore
from .llm import fish_speech
from .models import (
    GateResponse,
    Issue,
    Note,
    NoteRequest,
    PublicQuestion,
    Question,
    QuestionFeedback,
    ReviewAnswers,
    ReviewItem,
    SkipRequest,
    SubmitAnswers,
    Task,
    TaskUpdate,
)
from .schedule import make_scheduler
from .store import InMemoryStore, MongoStore, Store


COOKIE = "wk_auth"


def require_token(authorization: str = Header(default=""), wk_auth: str = Cookie(default="")) -> None:
    """Either a bearer token or the cookie that /go/<token> sets.

    The cookie exists so the app served from this host needs no setting up: open the link once
    in a window and that window stays signed in. A Home Screen install has its own cookie jar,
    same as its own storage, so opening the link there does the same job.

    compare_digest, not ==: a plain comparison leaks the token's length and prefix by timing.
    """
    token = get_settings().api_token
    if secrets.compare_digest(wk_auth, token) or secrets.compare_digest(authorization, f"Bearer {token}"):
        return
    raise HTTPException(status_code=401, detail="bad token")


_memory = InMemoryStore()
_memory_fruits = InMemoryFruitStore()


def get_store() -> Store:
    if get_settings().store == "memory":
        return _memory
    return MongoStore(get_db())


def today() -> str:
    return datetime.now(ZoneInfo(get_settings().timezone)).date().isoformat()


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    if cfg.api_token == "change-me" and not cfg.debug:
        raise RuntimeError("Set API_TOKEN to a real secret (or DEBUG=true for local dev).")
    if cfg.store == "memory":  # local dev: no Atlas, no scheduler
        yield
        return
    await ensure_indexes(get_db())
    scheduler = make_scheduler()
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)
        await close_client()


app = FastAPI(title="First Fruits", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
auth = [Depends(require_token)]


STATIC_DIR = Path(__file__).parent / "static"
STATIC = STATIC_DIR / "index.html"

# The page's own files: the icons, the manifest, the service worker, and the vendored KaTeX
# that renders the maths in an article. Mounted rather than listed one by one so adding an
# asset to preview/assets is the whole change.
if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    @app.get("/manifest.webmanifest", include_in_schema=False)
    def manifest() -> FileResponse:
        return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/sw.js", include_in_schema=False)
    def service_worker() -> FileResponse:
        return FileResponse(STATIC_DIR / "sw.js", media_type="text/javascript")


@app.get("/go/{key}")
def sign_in(key: str, request: Request) -> RedirectResponse:
    """The one link. Open it in any browser or Home Screen install and that window is set up:
    no server address to type, no token to paste, nothing to keep in sync between windows.

    Whoever holds this link holds the data, exactly like the bearer token it carries, so it is
    a bookmark and not something to post anywhere.
    """
    if not secrets.compare_digest(key, get_settings().api_token):
        raise HTTPException(status_code=404, detail="not found")
    r = RedirectResponse("/", status_code=303)
    r.set_cookie(
        COOKIE, get_settings().api_token, max_age=60 * 60 * 24 * 365,
        httponly=True, samesite="lax",
        # Secure on Railway, which is https. Not over plain http, or the browser drops the
        # cookie silently and local development looks broken for no visible reason.
        secure=request.url.scheme == "https",
        path="/",
    )
    return r


@app.get("/")
def app_page() -> FileResponse:
    """The app itself, served from the same origin as its data. No CORS, no stored address."""
    if not STATIC.exists():
        raise HTTPException(status_code=404, detail="the app page is not bundled in this build")
    return FileResponse(STATIC, media_type="text/html")


@app.get("/fruits/today", dependencies=auth)
async def fruits_today() -> dict:
    """This user's briefing for today: one section per fruit, plus what was skipped and why."""
    doc = await _fruit_store().get_briefing(get_settings().default_user_id, today())
    if doc is None:
        raise HTTPException(status_code=404, detail="no briefing for today yet")
    return doc


def _fruit_store():
    cfg = get_settings()
    return _memory_fruits if cfg.store == "memory" else MongoFruitStore(get_db())


def _vault() -> ConnectionVault:
    cfg = get_settings()
    try:
        return ConnectionVault(cfg.token_enc_key, _fruit_store())
    except ConnectionError_ as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/connect/google/start", dependencies=auth)
async def connect_google_start() -> dict:
    """Begin connecting Google Calendar. Returns the Google sign-in address to open."""
    cfg = get_settings()
    if not (cfg.google_client_id and cfg.google_client_secret and cfg.google_redirect_uri):
        raise HTTPException(status_code=503, detail="Google sign-in is not configured on this server")
    verifier, challenge = google_oauth.new_pkce()
    state = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    await _fruit_store().put_oauth_state(
        state, {"state": state, "user_id": cfg.default_user_id, "verifier": verifier, "expires_at": expires}
    )
    url = google_oauth.build_auth_url(cfg.google_client_id, cfg.google_redirect_uri, state, challenge)
    return {"url": url}


@app.get("/connect/google/callback")
async def connect_google_callback(code: str = "", state: str = "", error: str = "") -> RedirectResponse:
    """Google sends the browser back here. The state value, not a login, says which user began it."""
    cfg = get_settings()
    row = await _fruit_store().pop_oauth_state(state) if state else None
    if row is None:
        raise HTTPException(status_code=400, detail="unknown or already used sign-in state")
    expires = row["expires_at"]
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="sign-in expired; start again")
    if error or not code:
        return RedirectResponse("/?connect=cancelled", status_code=303)
    try:
        secret = await google_oauth.exchange_code(
            cfg.google_client_id, cfg.google_client_secret, cfg.google_redirect_uri, code, row["verifier"]
        )
    except google_oauth.GoogleAuthError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    await _vault().save(row["user_id"], "conn_gcal", secret, reason="connected Google Calendar")
    return RedirectResponse("/?connect=google", status_code=303)


@app.delete("/connect/{ref}", dependencies=auth)
async def disconnect(ref: str) -> dict:
    """Forget one connection. The stored secret is deleted, and the deletion is logged."""
    await _vault().revoke(get_settings().default_user_id, ref)
    return {"ok": True}


@app.get("/connect/audit", dependencies=auth)
async def connection_audit() -> list[dict]:
    """Who read which connection and why. Never holds a secret."""
    return await _fruit_store().list_audit(get_settings().default_user_id)


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


@app.get("/issue/today", dependencies=auth)
async def issue_today(store: Store = Depends(get_store)) -> Issue:
    """Today's newsletter issue; the app falls back to its cached copy on 404."""
    issue = await store.get_issue(today())
    if issue is None:
        raise HTTPException(status_code=404, detail="issue not built yet")
    return issue


@app.get("/quiz/today", dependencies=auth)
async def quiz_today(store: Store = Depends(get_store)) -> list[PublicQuestion]:
    issue = await store.get_issue(today())
    if issue is None:
        raise HTTPException(status_code=404, detail="issue not built yet")
    return [PublicQuestion(id=q.id, prompt=q.prompt, choices=q.choices) for q in issue.questions]


@app.post("/quiz/submit", dependencies=auth)
async def quiz_submit(body: SubmitAnswers, store: Store = Depends(get_store)) -> GateResponse:
    day = today()
    issue = await store.get_issue(day)
    if issue is None:
        raise HTTPException(status_code=404, detail="issue not built yet")
    tries = await store.tries_used(day)
    if tries >= recall.MAX_TRIES:
        return GateResponse(result="locked", score=0.0, tries_used=tries)

    outcomes = [body.answers.get(q.id) == q.answer_index for q in issue.questions]
    # Only the first attempt schedules the cards. By the second the reader has been told his
    # score and has seen the same eight questions, so those answers measure the retry, not
    # what he remembered, and counting them would also review each card twice in one sitting.
    if tries == 0:
        for q, ok in zip(issue.questions, outcomes):
            card_id = f"{day}:{q.id}"
            state = await store.get_card(card_id) or recall.new_card_state()
            new_state, due = recall.review(state, ok)
            await store.put_card(card_id, new_state, _utc(due))

    result = recall.gate_result(outcomes, tries_used=tries + 1)
    value = recall.score(outcomes)
    await store.record_attempt(day, value, passed=result == "unlocked")
    # The right answers go out only once the gate has resolved. After a failed first attempt
    # they stay back, or the second attempt would be copied out of the first.
    review = (
        [recall.feedback(q, body.answers.get(q.id)) for q in issue.questions]
        if result != "retry"
        else []
    )
    return GateResponse(result=result, score=value, tries_used=tries + 1, review=review)


def _utc(dt: datetime) -> str:
    """One format for every stored due time, so comparing the strings is comparing the times."""
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


async def _due_reviews(store: Store) -> list[tuple[str, Question, str]]:
    """Earlier days' questions that are due, as (card id, question, day), most overdue first.

    A card whose issue or question no longer exists is skipped rather than raising, so one
    orphan can't take the whole review down.
    """
    day = today()
    cutoff = _utc(recall.end_of_day_utc(day, get_settings().timezone))
    issues: dict[str, Issue | None] = {}
    found: list[tuple[str, Question, str]] = []
    for card_id in await store.due_cards(cutoff, exclude_day=day, limit=50):
        card_day, _, qid = card_id.partition(":")
        if card_day not in issues:
            issues[card_day] = await store.get_issue(card_day)
        issue = issues[card_day]
        q = next((x for x in issue.questions if x.id == qid), None) if issue else None
        if q is not None:
            found.append((card_id, q, card_day))
        if len(found) == recall.REVIEW_LIMIT:
            break
    return found


@app.get("/quiz/review", dependencies=auth)
async def quiz_review(store: Store = Depends(get_store)) -> list[ReviewItem]:
    """Up to three earlier questions that are due today. Empty is a real answer: nothing due."""
    return [
        ReviewItem(id=cid, day=d, prompt=q.prompt, choices=q.choices)
        for cid, q, d in await _due_reviews(store)
    ]


@app.post("/quiz/review", dependencies=auth)
async def quiz_review_submit(body: ReviewAnswers, store: Store = Depends(get_store)) -> list[QuestionFeedback]:
    """Grade the review answers, move each card's due date, and show the right answers at once.

    Only cards that are due are graded. That is also what makes a double submit harmless: the
    first one moves the due date into the future, so the second finds nothing due and does
    nothing, rather than reviewing the same card twice. Review never touches the gate.
    """
    out: list[QuestionFeedback] = []
    for card_id, q, card_day in await _due_reviews(store):
        chosen = body.answers.get(card_id)
        if chosen is None:
            continue
        state = await store.get_card(card_id)
        if state is None:
            continue
        new_state, due = recall.review(state, chosen == q.answer_index)
        await store.put_card(card_id, new_state, _utc(due))
        out.append(recall.feedback(q, chosen, id=card_id, day=card_day))
    return out


@app.post("/quiz/skip", dependencies=auth)
async def quiz_skip(body: SkipRequest, store: Store = Depends(get_store)) -> dict:
    """The emergency skip. It always opens the day, and it is always on the record:
    the point of the gate is that going round it costs something to look at later."""
    day = today()
    await store.record_skip(day, body.reason)
    return {"unlocked": True, "skips_today": len(await store.list_skips(day))}


@app.get("/quiz/skips", dependencies=auth)
async def quiz_skips(store: Store = Depends(get_store)) -> dict:
    return {"skips": await store.list_skips(today())}


@app.post("/notes", dependencies=auth)
async def add_note(body: NoteRequest, store: Store = Depends(get_store)) -> Note:
    """Anything he says during the day. The server stamps the time so the phone's clock,
    time zone and offline queueing can't reorder the day."""
    note = Note(at=datetime.now(timezone.utc).isoformat(timespec="seconds"), text=body.text.strip(), kind=body.kind)
    await store.add_note(today(), note)
    return note


@app.get("/notes/today", dependencies=auth)
async def notes_today(store: Store = Depends(get_store)) -> list[Note]:
    return await store.list_notes(today())


@app.get("/notes/today.md", dependencies=auth)
async def notes_markdown(store: Store = Depends(get_store)) -> PlainTextResponse:
    """The day as one markdown file. This is what the evening run reads and acts on."""
    day = today()
    return PlainTextResponse(
        day_log_markdown(day, await store.list_notes(day), await store.list_tasks(day)),
        media_type="text/markdown; charset=utf-8",
    )


@app.post("/notes/process-now", dependencies=auth)
async def process_now(store: Store = Depends(get_store)) -> dict:
    """Hand the day log to the evening run. Nothing polls the flag, so this marks the entries
    as handed over and the work happens at 10:30. See docs/DECISIONS.md."""
    day = today()
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sent = await store.mark_notes_sent(day, at)
    await store.set_processing(day, True)
    return {"requested": True, "date": day, "sent": sent, "at": at}


@app.get("/notes/pending", dependencies=auth)
async def process_pending(store: Store = Depends(get_store)) -> dict:
    return {"requested": await store.processing_requested(today())}


async def _require_gate(store: Store) -> None:
    """The lock, when ENFORCE_GATE is on: the day does not open until recall is passed or a
    skip is on the record. Off by default; see config."""
    if not get_settings().enforce_gate:
        return
    if not await store.gate_open(today()):
        raise HTTPException(status_code=423, detail="recall not passed yet")


@app.get("/tasks/today", dependencies=auth)
async def tasks_today(store: Store = Depends(get_store)) -> list[Task]:
    await _require_gate(store)
    return await store.list_tasks(today())


@app.post("/tasks/{task_id}", dependencies=auth)
async def update_task(task_id: str, body: TaskUpdate, store: Store = Depends(get_store)) -> Task:
    task = await store.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="no such task")
    # exclude_unset, or marking a task done would blank the note the evening check wrote.
    task = task.model_copy(update=body.model_dump(exclude_unset=True))
    await store.put_task(task)
    return task


@app.get("/jarvis/briefing", dependencies=auth)
async def jarvis_briefing(store: Store = Depends(get_store)) -> dict:
    """The day rundown as text. Does not touch Fish Audio."""
    day = today()
    text = build_briefing(day, await store.list_tasks(day), await store.get_issue(day))
    return {"text": text}


@app.get("/jarvis/speak", dependencies=auth)
async def jarvis_speak(store: Store = Depends(get_store)) -> StreamingResponse:
    """Opt-in voice: only runs when the user taps Jarvis, so credits are spent only then."""
    day = today()
    text = build_briefing(day, await store.list_tasks(day), await store.get_issue(day))
    return StreamingResponse(fish_speech(text), media_type="audio/mpeg")


@app.get("/readings/today", dependencies=auth)
async def readings_today(store: Store = Depends(get_store)) -> dict:
    """Today's Mass readings, fetched server-side and kept in the database.

    The morning automation reads them from there rather than fetching the feed itself: a
    scheduled run asking to visit a website has to ask for approval, and nobody is awake at
    5:37 to give it. See docs/DECISIONS.md.
    """
    day = today()
    stored = await store.get_readings(day)
    if stored is not None:
        return {"date": day, "sections": stored, "source": "stored"}
    try:
        from datetime import date as _date

        from .sources.usccb import fetch_sections

        sections = await fetch_sections(_date.fromisoformat(day))
        await store.save_readings(day, sections)
        return {"date": day, "sections": sections, "source": "fetched"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"readings unavailable: {exc}") from exc


@app.get("/issues", dependencies=auth)
async def issue_archive(store: Store = Depends(get_store)) -> list[dict]:
    """Every issue ever written, newest first. Nothing is ever deleted."""
    return await store.list_issue_dates()


@app.get("/issue/{day}", dependencies=auth)
async def issue_by_date(day: str, store: Store = Depends(get_store)) -> Issue:
    issue = await store.get_issue(day)
    if issue is None:
        raise HTTPException(status_code=404, detail=f"no issue for {day}")
    return issue


@app.get("/regularity", dependencies=auth)
async def regularity(store: Store = Depends(get_store)) -> dict:
    """Consistency of his start time, which is the best-evidenced thing this app can measure.
    See docs/RESEARCH.md."""
    from .regularity import summarise, window

    day = today()
    return summarise(await store.recent_mornings(window(day)), day, get_settings().timezone)


@app.get("/evening/summary", dependencies=auth)
async def evening_summary(store: Store = Depends(get_store)) -> dict:
    """What the 10:30pm check found, until push notifications are set up."""
    return {"text": await store.get_summary(today())}


@app.get("/day", dependencies=auth)
async def day_plan(store: Store = Depends(get_store)) -> dict:
    """Calendar events (with overlaps flagged) and the latest inbox subjects.

    The iCal and IMAP paths are optional, so their imports stay inside the branches that
    use them: a missing optional dependency must not take the whole day plan down.
    """
    from datetime import date as _date

    await _require_gate(store)
    cfg = get_settings()
    out: dict = {"date": today(), "events": [], "mail": [], "errors": []}
    if cfg.ics_url:
        try:
            from .sources.calendar_ics import fetch_day

            events = await fetch_day(cfg.ics_url, _date.fromisoformat(today()), cfg.timezone)
            out["events"] = [e.model_dump() for e in events]
        except Exception as e:  # a dead link should not hide the rest of the day
            out["errors"].append(f"calendar: {type(e).__name__}")
    else:
        stored = await store.get_day(today())  # written by the daily automation
        if stored:
            out["events"] = stored.get("events", [])
            out["mail"] = stored.get("mail", [])
            out["source"] = "automation"
        else:
            out["errors"].append("No day plan stored for today yet; the morning automation writes it.")
    if cfg.gmail_user and cfg.gmail_app_password:
        try:
            from .sources.gmail_imap import recent_mail

            out["mail"] = [m.model_dump() for m in await recent_mail(cfg.gmail_user, cfg.gmail_app_password)]
        except Exception as e:
            out["errors"].append(f"mail: {type(e).__name__}")
    elif not out["mail"] and "source" not in out:
        out["errors"].append("No inbox summary stored for today yet.")
    return out


@app.post("/dev/seed", dependencies=auth)
async def dev_seed(store: Store = Depends(get_store)) -> dict:
    """Local dev only (STORE=memory and DEBUG=true): fill today with a demo issue and tasks."""
    cfg = get_settings()
    if not (cfg.debug and cfg.store == "memory"):
        raise HTTPException(status_code=404, detail="not found")
    from .seed import demo_day, demo_issue, demo_tasks

    day = today()
    await store.save_issue(demo_issue(day))
    await store.save_day(day, demo_day(day))
    for t in demo_tasks(day):
        await store.put_task(t)
    # Clear the day's recall attempts so the gate can be exercised repeatedly in a test run.
    getattr(store, "attempts", []).clear()
    # Three earlier-day questions that are already due, so the review step has something to
    # show. Demo data in a dev-only route, like everything else seeded here.
    getattr(store, "cards", {}).clear()
    earlier = (datetime.fromisoformat(day) - timedelta(days=2)).date().isoformat()
    await store.save_issue(demo_issue(earlier))
    overdue = datetime.now(timezone.utc) - timedelta(hours=6)
    for n in range(3):
        state, _ = recall.review(recall.new_card_state(), False, now=overdue - timedelta(days=1))
        await store.put_card(f"{earlier}:q{n}", state, _utc(overdue))
    return {"seeded": day, "review_from": earlier}
