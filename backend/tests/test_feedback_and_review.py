"""Right answers after the gate, and earlier days coming back.

Feedback is the largest measured effect available to a quiz (a testing effect of about g=0.39
without it, 0.73 with), and the repetition is the second. The risks are in the edges: leaking
the answers to a retry, reviewing a card twice, and a review that quietly never shows up.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import main, recall
from app.models import Issue
from app.seed import demo_issue
from app.store import InMemoryStore

H = {"Authorization": "Bearer testtok"}
RIGHT = [0, 1, 0, 1, 1, 0, 1, 1]  # the demo issue's answer_index, in order


def _day(offset: int) -> str:
    base = datetime.fromisoformat(main.today())
    return (base + timedelta(days=offset)).date().isoformat()


def _issue(day: str, explain: bool = True) -> Issue:
    issue = demo_issue(day)
    if explain:
        issue.questions[0].explanation = "Wages feed into prices, so hiring moves inflation."
    return issue


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(main.get_settings(), "api_token", "testtok")
    store = InMemoryStore()
    main.app.dependency_overrides[main.get_store] = lambda: store
    try:
        yield TestClient(main.app), store
    finally:
        main.app.dependency_overrides.clear()


def _answers(correct: int) -> dict:
    """The first `correct` answers right, the rest deliberately wrong."""
    return {f"q{i}": (RIGHT[i] if i < correct else (RIGHT[i] + 1) % 4) for i in range(8)}


async def _seed(store: InMemoryStore, day: str, **kw):
    await store.save_issue(_issue(day, **kw))


def test_a_pass_shows_every_right_answer(api):
    c, store = api
    import asyncio

    asyncio.run(_seed(store, main.today()))
    r = c.post("/quiz/submit", json={"answers": _answers(8)}, headers=H).json()
    assert r["result"] == "unlocked" and len(r["review"]) == 8
    first = r["review"][0]
    assert first["correct"] is True and first["correct_index"] == 0
    assert first["explanation"].startswith("Wages feed")
    assert r["review"][1]["explanation"] == "", "no reason is invented when none was written"


def test_a_failed_first_attempt_does_not_leak_the_answers(api):
    """After a miss the review is withheld, or the retry is just copying the answers out."""
    c, store = api
    import asyncio

    asyncio.run(_seed(store, main.today()))
    r = c.post("/quiz/submit", json={"answers": _answers(3)}, headers=H).json()
    assert r["result"] == "retry"
    assert r["review"] == []
    assert "correct_index" not in str(r) and "answer_index" not in str(r)


def test_running_out_of_tries_shows_the_answers_so_the_miss_still_teaches(api):
    c, store = api
    import asyncio

    asyncio.run(_seed(store, main.today()))
    assert c.post("/quiz/submit", json={"answers": _answers(3)}, headers=H).json()["review"] == []
    r = c.post("/quiz/submit", json={"answers": _answers(4)}, headers=H).json()
    assert r["result"] == "locked" and len(r["review"]) == 8
    wrong = [x for x in r["review"] if not x["correct"]]
    assert len(wrong) == 4 and all(x["chosen"] != x["correct_index"] for x in wrong)


def test_the_phone_still_cannot_read_answers_before_submitting(api):
    c, store = api
    import asyncio

    asyncio.run(_seed(store, main.today()))
    body = c.get("/quiz/today", headers=H).text
    assert "answer_index" not in body and "explanation" not in body


def test_only_the_first_attempt_schedules_the_cards(api):
    """On the retry he has seen his score and the same questions, so those answers measure the
    retry. They also must not review each card a second time in one sitting."""
    c, store = api
    import asyncio

    asyncio.run(_seed(store, main.today()))
    c.post("/quiz/submit", json={"answers": _answers(3)}, headers=H)
    after_first = {k: dict(v) for k, v in store.cards.items()}
    assert len(after_first) == 8
    c.post("/quiz/submit", json={"answers": _answers(8)}, headers=H)  # would be all Good
    assert store.cards == after_first, "the second attempt rewrote the schedule"


def test_a_wrong_first_answer_comes_back_tomorrow_and_a_right_one_does_not(api):
    c, store = api
    import asyncio

    asyncio.run(_seed(store, main.today()))
    c.post("/quiz/submit", json={"answers": _answers(7)}, headers=H)  # q7 wrong
    now = datetime.now(timezone.utc)
    wrong = datetime.fromisoformat(store.cards[f"{main.today()}:q7"]["due"])
    right = datetime.fromisoformat(store.cards[f"{main.today()}:q0"]["due"])
    assert timedelta(hours=20) < wrong - now < timedelta(hours=28)
    assert right - now >= timedelta(days=1, hours=20)


# ---------- earlier days coming back ----------


async def _card_due(store, card_id: str, due: datetime):
    state, _ = recall.review(recall.new_card_state(), False, now=due - timedelta(days=1))
    await store.put_card(card_id, state, main._utc(due))


def test_nothing_due_is_an_empty_list_not_an_error(api):
    c, store = api
    r = c.get("/quiz/review", headers=H)
    assert r.status_code == 200 and r.json() == []


def test_a_card_that_fell_due_yesterday_comes_back_without_its_answer(api):
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _card_due(store, f"{y}:q3", datetime.now(timezone.utc) - timedelta(hours=5))

    asyncio.run(go())
    items = c.get("/quiz/review", headers=H).json()
    assert [i["id"] for i in items] == [f"{y}:q3"] and items[0]["day"] == y
    assert "answer" not in str(items) and "correct" not in str(items)


def test_a_card_due_later_today_still_counts_as_due_today(api):
    c, store = api
    import asyncio

    y = _day(-2)
    tz_end = recall.end_of_day_utc(main.today(), main.get_settings().timezone)
    almost_midnight = tz_end - timedelta(minutes=10)

    async def go():
        await _seed(store, y)
        await _card_due(store, f"{y}:q1", almost_midnight)
        await _card_due(store, f"{y}:q2", tz_end + timedelta(minutes=10))  # tomorrow

    asyncio.run(go())
    assert [i["id"] for i in c.get("/quiz/review", headers=H).json()] == [f"{y}:q1"]


def test_todays_own_cards_never_review_themselves(api):
    c, store = api
    import asyncio

    async def go():
        await _seed(store, main.today())
        await _card_due(store, f"{main.today()}:q0", datetime.now(timezone.utc) - timedelta(hours=1))

    asyncio.run(go())
    assert c.get("/quiz/review", headers=H).json() == []


def test_a_backlog_drains_three_at_a_time_most_overdue_first(api):
    c, store = api
    import asyncio

    y = _day(-3)

    async def go():
        await _seed(store, y)
        for n in range(8):  # q0 is the most overdue
            await _card_due(store, f"{y}:q{n}", datetime.now(timezone.utc) - timedelta(days=10 - n))

    asyncio.run(go())
    ids = [i["id"] for i in c.get("/quiz/review", headers=H).json()]
    assert ids == [f"{y}:q0", f"{y}:q1", f"{y}:q2"]


def test_an_orphan_card_is_skipped_not_fatal(api):
    """A card whose issue is gone must not take the review down."""
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _card_due(store, "2026-01-01:q0", datetime.now(timezone.utc) - timedelta(days=60))  # no issue
        await _card_due(store, f"{y}:q99", datetime.now(timezone.utc) - timedelta(days=30))  # no question
        await _card_due(store, f"{y}:q2", datetime.now(timezone.utc) - timedelta(hours=2))

    asyncio.run(go())
    assert [i["id"] for i in c.get("/quiz/review", headers=H).json()] == [f"{y}:q2"]


def test_answering_a_review_grades_it_reschedules_it_and_shows_the_answer(api):
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _card_due(store, f"{y}:q0", datetime.now(timezone.utc) - timedelta(hours=3))

    asyncio.run(go())
    before = store.cards[f"{y}:q0"]["due"]
    out = c.post("/quiz/review", json={"answers": {f"{y}:q0": 0}}, headers=H).json()
    assert len(out) == 1 and out[0]["correct"] is True and out[0]["correct_index"] == 0
    assert out[0]["explanation"].startswith("Wages") and out[0]["day"] == y
    assert store.cards[f"{y}:q0"]["due"] > before
    assert c.get("/quiz/review", headers=H).json() == [], "it is no longer due"


def test_submitting_a_review_twice_reviews_the_card_once(api):
    """The double-tap bug class this repo has met three times, at the server this time."""
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _card_due(store, f"{y}:q0", datetime.now(timezone.utc) - timedelta(hours=3))

    asyncio.run(go())
    c.post("/quiz/review", json={"answers": {f"{y}:q0": 0}}, headers=H)
    state_after_one = dict(store.cards[f"{y}:q0"])
    again = c.post("/quiz/review", json={"answers": {f"{y}:q0": 0}}, headers=H).json()
    assert again == [] and store.cards[f"{y}:q0"] == state_after_one


def test_a_wrong_review_answer_brings_it_back_tomorrow(api):
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _card_due(store, f"{y}:q0", datetime.now(timezone.utc) - timedelta(hours=3))

    asyncio.run(go())
    out = c.post("/quiz/review", json={"answers": {f"{y}:q0": 3}}, headers=H).json()
    assert out[0]["correct"] is False
    gap = datetime.fromisoformat(store.cards[f"{y}:q0"]["due"]) - datetime.now(timezone.utc)
    assert timedelta(hours=20) < gap < timedelta(hours=28)


def test_review_answers_for_cards_that_are_not_due_are_ignored(api):
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _card_due(store, f"{y}:q0", datetime.now(timezone.utc) + timedelta(days=5))

    asyncio.run(go())
    before = dict(store.cards[f"{y}:q0"])
    assert c.post("/quiz/review", json={"answers": {f"{y}:q0": 0, "bogus:q1": 2}}, headers=H).json() == []
    assert store.cards[f"{y}:q0"] == before


def test_review_never_touches_the_gate(api):
    """Old questions are practice. Failing them must not lock the day or spend an attempt."""
    c, store = api
    import asyncio

    y = _day(-1)

    async def go():
        await _seed(store, y)
        await _seed(store, main.today())
        await _card_due(store, f"{y}:q0", datetime.now(timezone.utc) - timedelta(hours=3))

    asyncio.run(go())
    c.post("/quiz/review", json={"answers": {f"{y}:q0": 3}}, headers=H)
    assert store.attempts == []
    assert asyncio.run(store.gate_open(main.today())) is False  # unchanged, not locked or opened
