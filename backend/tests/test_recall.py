from datetime import datetime, timedelta, timezone

from app import recall


def test_gate_unlocks_at_seventy_percent():
    answers = [True] * 7 + [False] * 3
    assert recall.gate_result(answers, tries_used=1) == "unlocked"


def test_gate_retry_then_locked():
    answers = [True] * 6 + [False] * 4
    assert recall.gate_result(answers, tries_used=1) == "retry"
    assert recall.gate_result(answers, tries_used=2) == "locked"


def test_empty_answers_score_zero():
    assert recall.score([]) == 0.0


def test_a_wrong_answer_comes_back_tomorrow_and_a_right_one_later():
    """The scheduler is for a once-a-day app, so nothing may come due in minutes.

    py-fsrs defaults to 1 and 10 minute learning steps; with them a right answer came due in
    about 14 minutes and a wrong one in about 1. This app reviews a card at most once a day,
    so a card could never get past that, and nothing here was ever re-asked.
    """
    now = datetime(2026, 11, 27, 7, 0, tzinfo=timezone.utc)
    state = recall.new_card_state()
    _, due_right = recall.review(state, correct=True, now=now)
    _, due_wrong = recall.review(state, correct=False, now=now)
    assert due_wrong - now == timedelta(days=1)
    assert due_right - now >= timedelta(days=2)
    assert due_right > due_wrong


def test_each_correct_review_pushes_the_next_one_further_out():
    """The ladder that makes spacing worth having: gaps must grow, not repeat."""
    t = datetime(2026, 11, 27, 7, 0, tzinfo=timezone.utc)
    state, gaps = recall.new_card_state(), []
    for _ in range(4):
        state, due = recall.review(state, correct=True, now=t)
        gaps.append(due - t)
        t = due
    assert gaps == sorted(gaps) and len(set(gaps)) == 4, gaps
    assert gaps[0] >= timedelta(days=1)


def test_a_card_made_under_the_old_settings_still_reviews():
    """Cards already in Atlas were created with minute-scale learning steps. They must load
    and move to a day-scale interval rather than raising or staying stuck."""
    from fsrs import Card, Rating, Scheduler

    t = datetime(2026, 11, 28, 7, 0, tzinfo=timezone.utc)
    old, _ = Scheduler().review_card(Card(), Rating.Good, review_datetime=t)  # old defaults
    assert old.due - t < timedelta(hours=1), "premise: the old card is minutes away"
    new_state, due = recall.review(old.to_dict(), correct=True, now=t + timedelta(days=1))
    assert due - (t + timedelta(days=1)) >= timedelta(days=1)
    assert new_state["state"] == 2  # Review


def test_a_card_due_later_today_counts_as_due_today():
    """A card first seen at 07:05 and due in 2 days is due at 07:05 two days on, while the next
    quiz opens at 07:03. Comparing to 'now' would miss it by two minutes every time."""
    cutoff = recall.end_of_day_utc("2026-12-02", "America/New_York")
    due_at_705_local = datetime(2026, 12, 2, 12, 5, tzinfo=timezone.utc)  # 07:05 EST
    assert due_at_705_local < cutoff
    assert datetime(2026, 12, 3, 5, 0, tzinfo=timezone.utc) == cutoff  # midnight EST


def test_the_day_boundary_follows_daylight_saving():
    assert recall.end_of_day_utc("2026-03-08", "America/New_York").hour == 4  # EDT, UTC-4
    assert recall.end_of_day_utc("2026-11-30", "America/New_York").hour == 5  # EST, UTC-5
