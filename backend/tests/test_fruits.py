"""Fruit manifests, the loader and the morning runner.

The guard tests inject the bug on purpose (a write fruit in a morning run) and check that the
runner refuses it, logs it and never calls its handler.
"""

import asyncio
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.fruits import FruitManifest, FruitOutput, load_manifests, run_morning

BACKEND = Path(__file__).resolve().parent.parent


def manifest(**over) -> FruitManifest:
    base = dict(name="calendar", description="Today's events.", user_id="eli", ask="3 bullets.")
    base.update(over)
    return FruitManifest(**base)


class Good:
    async def preflight(self, m):
        return None

    async def run(self, m):
        return FruitOutput(text=f"output of {m.name}")


class Down(Good):
    async def preflight(self, m):
        return "token expired"


class Boom(Good):
    async def run(self, m):
        raise RuntimeError("api returned 500")


class Slow(Good):
    async def run(self, m):
        await asyncio.sleep(5)
        return FruitOutput(text="too late")


class Wrong(Good):
    async def run(self, m):
        return {"text": "not a FruitOutput"}


class MustNotRun(Good):
    async def preflight(self, m):  # pragma: no cover - fails the test if reached
        raise AssertionError("handler touched in a morning run")

    async def run(self, m):  # pragma: no cover
        raise AssertionError("handler touched in a morning run")


# schema ---------------------------------------------------------------------------------------


def test_manifest_defaults_to_read_and_enabled():
    m = manifest()
    assert m.mode == "read" and m.enabled and m.on_error == "skip"


def test_manifest_rejects_a_pasted_secret_as_an_extra_field():
    with pytest.raises(ValidationError):
        FruitManifest(name="gmail", description="x", user_id="eli", token="ya29.secret")


def test_auth_needs_a_secret_pointer_unless_none():
    with pytest.raises(ValidationError):
        manifest(auth={"type": "oauth2"})
    assert manifest(auth={"type": "oauth2", "secret_ref": "conn_gcal"}).auth.secret_ref == "conn_gcal"


def test_secret_ref_must_look_like_a_pointer_not_a_token():
    with pytest.raises(ValidationError):
        manifest(auth={"type": "api_key", "secret_ref": "ya29.A0Af-secret/value"})


def test_read_fruit_cannot_declare_a_write_tool():
    with pytest.raises(ValidationError):
        manifest(tools=[{"name": "delete_event", "read_only": False}])
    assert manifest(mode="write", tools=[{"name": "delete_event", "read_only": False}]).mode == "write"


def test_ask_has_a_length_cap():
    with pytest.raises(ValidationError):
        manifest(ask="x" * 1001)


# loader ---------------------------------------------------------------------------------------


def test_shipped_bible_manifest_loads():
    result = load_manifests(BACKEND / "app" / "fruits" / "manifests")
    assert [m.name for m in result.manifests] == ["bible"]
    assert result.problems == []


def test_one_bad_file_does_not_stop_the_others(tmp_path):
    (tmp_path / "good.yaml").write_text("name: ok\ndescription: fine\nuser_id: eli\n")
    (tmp_path / "bad.yaml").write_text("name: Not A Slug\ndescription: x\nuser_id: eli\n")
    (tmp_path / "broken.yaml").write_text("name: [unclosed\n")
    (tmp_path / "notes.txt").write_text("ignored")
    result = load_manifests(tmp_path)
    assert [m.name for m in result.manifests] == ["ok"]
    assert sorted(p.file for p in result.problems) == ["bad.yaml", "broken.yaml"]


def test_duplicate_names_for_one_user_are_refused(tmp_path):
    body = "name: dup\ndescription: x\nuser_id: eli\n"
    (tmp_path / "a.yaml").write_text(body)
    (tmp_path / "b.yaml").write_text(body)
    result = load_manifests(tmp_path)
    assert len(result.manifests) == 1 and result.problems[0].reason.startswith("duplicate")


def test_missing_folder_is_a_problem_not_a_crash(tmp_path):
    result = load_manifests(tmp_path / "nope")
    assert result.manifests == [] and result.problems


# runner ---------------------------------------------------------------------------------------


def run(manifests, handlers, **kw):
    return asyncio.run(run_morning(manifests, handlers, user_id="eli", **kw))


def test_good_fruit_returns_output_and_carries_its_ask():
    report = run([manifest()], {"calendar": Good()})
    assert [r.status for r in report.results] == ["ok"]
    assert report.results[0].output.text == "output of calendar"
    assert report.results[0].ask == "3 bullets."
    assert report.skip_note() == ""


def test_write_fruit_is_refused_logged_and_never_called(caplog):
    w = manifest(name="calendar-writer", mode="write", tools=[{"name": "create_event", "read_only": False}])
    with caplog.at_level(logging.ERROR, logger="fruits"):
        report = run([w, manifest()], {"calendar-writer": MustNotRun(), "calendar": Good()})
    assert report.refused == ["calendar-writer"]
    assert any("GUARD" in rec.message for rec in caplog.records)
    by_name = {r.fruit: r for r in report.results}
    assert by_name["calendar-writer"].status == "skipped"
    assert by_name["calendar"].status == "ok"  # the guard did not stop the run


def test_failures_are_recorded_and_the_run_continues():
    ms = [manifest(name=n) for n in ("down", "boom", "slow", "wrong", "fine")]
    ms[2] = manifest(name="slow", timeout_seconds=0.05)
    handlers = {"down": Down(), "boom": Boom(), "slow": Slow(), "wrong": Wrong(), "fine": Good()}
    report = run(ms, handlers)
    reasons = {r.fruit: r.reason for r in report.results}
    assert reasons["down"] == "CONNECTOR UNAVAILABLE: token expired"
    assert reasons["boom"] == "RuntimeError: api returned 500"
    assert reasons["slow"].startswith("timed out")
    assert reasons["wrong"] == "malformed output"
    assert [r.fruit for r in report.ok] == ["fine"]
    assert report.skip_note().startswith("Skipped this morning: down (CONNECTOR UNAVAILABLE")


def test_fruit_without_a_handler_is_skipped():
    report = run([manifest()], {})
    assert report.results[0].reason == "no handler registered"


def test_other_users_and_disabled_fruits_are_left_out():
    ms = [manifest(), manifest(name="other", user_id="sam"), manifest(name="off", enabled=False)]
    report = run(ms, {"calendar": Good(), "other": MustNotRun(), "off": MustNotRun()})
    assert [r.fruit for r in report.results] == ["calendar"]


def test_long_output_is_cut_to_the_cap():
    class Long(Good):
        async def run(self, m):
            return FruitOutput(text="x" * 9000)

    report = run([manifest()], {"calendar": Long()}, max_chars=100)
    assert len(report.results[0].output.text) == 100


def test_end_to_end_on_a_tiny_fixture(tmp_path):
    """Folder of manifests in, one report out: a good fruit, a broken file, a write fruit."""
    (tmp_path / "bible.yaml").write_text("name: bible\ndescription: Readings.\nuser_id: eli\nask: Show them.\n")
    (tmp_path / "gmail.yaml").write_text(
        "name: gmail\ndescription: Inbox.\nuser_id: eli\nauth: {type: oauth2, secret_ref: conn_gmail}\n"
    )
    (tmp_path / "writer.yaml").write_text(
        "name: writer\ndescription: Edits.\nuser_id: eli\nmode: write\n"
        "tools: [{name: create_event, read_only: false}]\n"
    )
    (tmp_path / "typo.yaml").write_text("name: typo\ndescription: x\nuser_id: eli\nmodde: read\n")
    loaded = load_manifests(tmp_path)
    assert [p.file for p in loaded.problems] == ["typo.yaml"]
    handlers = {"bible": Good(), "gmail": Down(), "writer": MustNotRun()}
    report = run(loaded.manifests, handlers)
    assert [r.fruit for r in report.ok] == ["bible"]
    assert report.refused == ["writer"]
    assert "gmail (CONNECTOR UNAVAILABLE: token expired)" in report.skip_note()
