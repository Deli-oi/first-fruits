"""Read to me in the Fish voice: the text comes from the stored issue, long text is sent in pieces,
and a finished reading is kept so a second tap costs nothing."""

import pytest
from fastapi.testclient import TestClient

from app import main, speech
from app.seed import demo_issue


def test_maths_is_spoken_as_the_word_formula_and_escaped_dollars_stay():
    out = speech.spoken(r"Cost is \$5 and $x^2 + y$ grows; so $$E=mc^2$$ holds.")
    assert out == "Cost is $5 and formula grows; so formula holds."


def test_the_issue_text_has_readings_terms_and_bodies_and_no_raw_tex():
    issue = demo_issue("2026-12-01")
    issue.articles[0].body = "First paragraph with $a+b$.\n\nSecond paragraph."
    text = speech.issue_text(issue)
    assert text.startswith("2026-12-01.")
    assert "formula" in text and "$a+b$" not in text
    assert "First paragraph" in text and "Second paragraph" in text
    assert issue.articles[0].title in text


def test_long_text_is_cut_on_sentence_ends_and_no_piece_is_too_long():
    text = " ".join(f"This is sentence number {i}." for i in range(400))
    pieces = speech.chunks(text, size=500)
    assert len(pieces) > 1 and all(len(p) <= 500 for p in pieces)
    assert " ".join(pieces).split() == text.split()  # nothing lost, nothing added
    assert all(p.endswith(".") for p in pieces)


def test_one_enormous_sentence_is_still_cut():
    pieces = speech.chunks("word " * 1000, size=300)
    assert all(len(p) <= 300 for p in pieces) and " ".join(pieces).split() == ("word " * 1000).split()


@pytest.fixture(autouse=True)
def fresh_cache():
    speech._cache.clear()
    yield
    speech._cache.clear()


def test_a_finished_reading_is_kept_and_the_second_request_is_free():
    calls: list[str] = []

    def fake_voice(piece):
        calls.append(piece)
        yield b"AUDIO:" + piece[:5].encode()

    first = b"".join(speech.read_aloud("Hello there. General Kenobi.", fake_voice))
    again = b"".join(speech.read_aloud("Hello there. General Kenobi.", fake_voice))
    assert first == again and len(calls) == 1


def test_a_reading_that_stops_part_way_is_not_kept():
    def fake_voice(piece):
        yield b"x"

    gen = speech.read_aloud("One. Two. Three.", fake_voice)
    next(gen)
    gen.close()  # the phone went away
    assert speech._cache == {}


def test_only_the_last_few_readings_are_kept():
    def fake_voice(piece):
        yield b"x"

    for n in range(speech.KEEP + 2):
        b"".join(speech.read_aloud(f"Reading number {n}.", fake_voice))
    assert len(speech._cache) == speech.KEEP


def test_the_voice_is_part_of_the_cache_key(monkeypatch):
    s = main.get_settings()

    def fake_voice(piece):
        yield b"x"

    monkeypatch.setattr(s, "fish_voice_id", "voice-a")
    b"".join(speech.read_aloud("Same text.", fake_voice))
    monkeypatch.setattr(s, "fish_voice_id", "voice-b")
    b"".join(speech.read_aloud("Same text.", fake_voice))
    assert len(speech._cache) == 2


def test_the_route_reads_the_stored_issue_and_nothing_the_caller_sends(monkeypatch):
    s = main.get_settings()
    monkeypatch.setattr(s, "store", "memory")
    monkeypatch.setattr(s, "api_token", "tok")
    heard: list[str] = []

    def fake_voice(piece):
        heard.append(piece)
        yield b"mp3"

    monkeypatch.setattr(main, "fish_speech", fake_voice)
    client = TestClient(main.app)
    h = {"Authorization": "Bearer tok"}
    assert client.get("/issue/speak").status_code == 401
    main._memory.issues.pop(main.today(), None)
    assert client.get("/issue/speak", headers=h).status_code == 404
    issue = demo_issue(main.today())
    main._memory.issues[issue.date] = issue
    r = client.get("/issue/speak?text=buy+me+a+yacht", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == b"mp3" * len(heard)
    assert heard and "yacht" not in " ".join(heard) and issue.articles[0].title in " ".join(heard)


def test_a_sentence_with_no_spaces_at_all_is_still_cut():
    pieces = speech.chunks("x" * 1000, size=300)
    assert [len(p) for p in pieces] == [300, 300, 300, 100]
