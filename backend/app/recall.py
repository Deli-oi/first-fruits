"""Recall gate logic: FSRS scheduling plus the 70 percent / two-try unlock rule."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fsrs import Card, Rating, Scheduler

from .models import Question, QuestionFeedback

PASS_THRESHOLD = 0.70
MAX_TRIES = 2
# Earlier-day questions asked after the gate resolves. Capped so a backlog after a few
# missed days drains gently instead of arriving as a wall, and so it stays a short extra.
REVIEW_LIMIT = 3

# py-fsrs ships with learning steps of 1 and 10 minutes. Measured against this version, a
# correct first answer then came due in about 14 minutes and a wrong one in about 1, and a
# card never reached a day-scale interval at all, because this app reviews each card at
# most once a day. With the steps removed the same cards come due after 2, 11, 46 and 163
# days when right, or 1 day after a miss. Fuzzing is off so a due date can be predicted
# and tested; with one reader there is nobody to desynchronise from.
_scheduler = Scheduler(learning_steps=(), relearning_steps=(), enable_fuzzing=False)


def new_card_state() -> dict:
    """A fresh FSRS card, as a dict that can be stored in MongoDB."""
    return Card().to_dict()


def review(card_state: dict, correct: bool, now: datetime | None = None) -> tuple[dict, datetime]:
    """Apply one answer to a stored card. Returns (new state, next due time)."""
    now = now or datetime.now(timezone.utc)
    card = Card.from_dict(card_state)
    rating = Rating.Good if correct else Rating.Again
    card, _log = _scheduler.review_card(card, rating, review_datetime=now)
    return card.to_dict(), card.due


def score(answers: list[bool]) -> float:
    if not answers:
        return 0.0
    return sum(answers) / len(answers)


def gate_result(answers: list[bool], tries_used: int) -> str:
    """'unlocked', 'retry', or 'locked' (out of tries; emergency skip is logged elsewhere)."""
    if score(answers) >= PASS_THRESHOLD:
        return "unlocked"
    return "retry" if tries_used < MAX_TRIES else "locked"


def end_of_day_utc(day: str, tz_name: str) -> datetime:
    """The first instant of the day after `day` in the user's zone, as UTC.

    A card is due if it falls before this. Comparing against "now" would miss cards by
    minutes: one first reviewed at 07:05 and due in 2 days is due at 07:05 two days later,
    while the next morning's quiz opens at 07:03. In a daily app a card due today is due.
    """
    y, m, d = (int(x) for x in day.split("-"))
    tomorrow = datetime.combine(date(y, m, d) + timedelta(days=1), time.min, tzinfo=ZoneInfo(tz_name))
    return tomorrow.astimezone(timezone.utc)


def feedback(q: Question, chosen: int | None, *, id: str | None = None, day: str = "") -> QuestionFeedback:
    return QuestionFeedback(
        id=id or q.id,
        prompt=q.prompt,
        choices=q.choices,
        chosen=chosen,
        correct_index=q.answer_index,
        correct=chosen == q.answer_index,
        explanation=q.explanation,
        day=day,
    )
