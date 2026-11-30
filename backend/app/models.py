from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Reading(BaseModel):
    label: str  # e.g. "First Reading", "Gospel"
    reference: str  # e.g. "Is 2:1-5"
    text: str


class Term(BaseModel):
    """One term or abbreviation, defined before the article that uses it.

    Eli asked for these so he can read the long technical piece without hitting an
    unexplained acronym halfway through. They are a separate field rather than a
    paragraph of the body so the app can show them as their own step and so an
    article that forgets them fails a check instead of reading as if nothing is missing.
    """

    term: str = Field(min_length=1, max_length=80)
    short: str = Field(min_length=1, max_length=300)  # one line, plain language


class Article(BaseModel):
    kind: Literal["missed_news", "research", "wildcard", "tech", "howto", "body"]
    title: str
    source_url: str = ""
    body: str  # written for reading on a screen; see docs/READER-PROFILE.md for the pitch
    # An optional labelled diagram, as an SVG document. Drawn when the subject is spatial,
    # sequential or architectural. The app sanitises it before rendering: see sanitizeSvg in
    # preview/template.html. Keep it under ~8 KB and give it a viewBox so it scales.
    svg: str = Field(default="", max_length=20000)
    # Defined up front, before the body. Required in practice for the long technical
    # article; the model allows an empty list because the short body piece rarely needs any.
    terms: list[Term] = Field(default_factory=list, max_length=20)


class Question(BaseModel):
    id: str
    prompt: str
    choices: list[str] = Field(min_length=2, max_length=5)
    answer_index: int
    topic: str = ""  # which reading or article it tests
    # One or two sentences on why the right answer is right. Shown only after the gate
    # resolves, never before, so it cannot leak the answer to a retry. Empty is allowed so
    # older issues still load; the app then shows the correct answer without a reason.
    explanation: str = Field(default="", max_length=600)

    @field_validator("answer_index")
    @classmethod
    def _in_range(cls, v: int, info) -> int:
        choices = info.data.get("choices") or []
        if not 0 <= v < len(choices):
            raise ValueError("answer_index out of range")
        return v


class Issue(BaseModel):
    date: str  # YYYY-MM-DD
    readings: list[Reading]
    reflection: str = ""
    critical: list[str] = []  # rare; empty on most days
    # Two by default: one long piece that teaches something, one short one on the body.
    # Three is still allowed so older issues keep validating. See docs/READER-PROFILE.md.
    articles: list[Article] = Field(min_length=2, max_length=3)
    questions: list[Question] = Field(min_length=6)

    def word_count(self) -> int:
        parts = [self.reflection] + [r.text for r in self.readings] + [a.body for a in self.articles]
        return sum(len(p.split()) for p in parts)


class PublicQuestion(BaseModel):
    """What the phone sees: no answers, so the gate can't be read off the wire."""

    id: str
    prompt: str
    choices: list[str]


class SubmitAnswers(BaseModel):
    answers: dict[str, int]  # question id -> chosen index


class Note(BaseModel):
    """One thing he said during the day. The server stamps the time, not the phone."""

    at: str  # ISO 8601, UTC
    text: str = Field(min_length=1, max_length=4000)
    kind: Literal["note", "reply"] = "note"
    # Set when the entry is handed to the evening run. Handed over, not acted on: nothing
    # polls the flag, so the work itself happens at 10:30.
    sent_at: str = ""


class NoteRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    kind: Literal["note", "reply"] = "note"


class SkipRequest(BaseModel):
    """Why the gate was skipped. Free text, kept short, written to the record."""

    reason: str = Field(default="", max_length=200)


class QuestionFeedback(BaseModel):
    """One question after it has been answered: what was chosen and what was right.

    id is the question id for today's quiz and the card id (day:qid) for an earlier day's
    question that came back for review. `day` is empty for today's.
    """

    id: str
    prompt: str
    choices: list[str]
    chosen: int | None
    correct_index: int
    correct: bool
    explanation: str = ""
    day: str = ""


class GateResponse(BaseModel):
    result: Literal["unlocked", "retry", "locked"]
    score: float
    tries_used: int
    # Filled in only when the gate has resolved (unlocked, or out of tries). On "retry" it is
    # empty on purpose: showing the right answers before a second attempt would turn the
    # retry into copying them out.
    review: list[QuestionFeedback] = Field(default_factory=list)


class ReviewItem(BaseModel):
    """An earlier day's question that FSRS says is due. No answer, like PublicQuestion."""

    id: str  # the card id, "YYYY-MM-DD:qN"
    day: str
    prompt: str
    choices: list[str]


class ReviewAnswers(BaseModel):
    answers: dict[str, int]  # card id -> chosen index


class Task(BaseModel):
    id: str
    date: str
    title: str
    status: Literal["open", "done", "not_done", "pushed"] = "open"
    note: str = ""
    push_to: str = ""  # YYYY-MM-DD when pushed
    source: str = ""  # which source detected it (gmail, github, ...)


class TaskUpdate(BaseModel):
    status: Literal["done", "not_done", "pushed"]
    note: str = ""
    push_to: str = ""
