"""The update notice: quiet, once a day, and off when the user says so."""

from __future__ import annotations

import io
import json
import time
from pathlib import Path

import pytest

from ui import update_check


@pytest.fixture(autouse=True)
def _scratch(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(update_check, "DATA_DIR", tmp_path)
    monkeypatch.setattr(update_check, "desktop_app_version", lambda: "0.1.6")


def _answer(monkeypatch, *tags: str | None) -> None:
    body = json.dumps([{"tag_name": tag} for tag in tags]).encode()
    monkeypatch.setattr(update_check.urllib.request, "urlopen", lambda *_a, **_k: io.BytesIO(body))


@pytest.mark.parametrize(
    ("tag", "shown"),
    [
        ("desktop-v0.1.7", "0.1.7"),
        ("desktop-v0.1.10", "0.1.10"),
        ("desktop-v0.1.6", None),
        ("desktop-v0.1.5", None),
        ("nightly", None),
        (None, None),
    ],
)
def test_only_a_newer_version_is_announced(monkeypatch, tag, shown):
    _answer(monkeypatch, tag)
    update_check.check_now()
    assert update_check.available_update() == shown


def test_the_highest_version_wins_whatever_the_order(monkeypatch):
    _answer(monkeypatch, "v0.1.9-alpha-audio-tools", "v0.1.10-alpha-audio-tools", "v0.1.8")
    update_check.check_now()
    assert update_check.available_update() == "0.1.10"


def test_an_unexpected_answer_is_ignored(monkeypatch):
    monkeypatch.setattr(
        update_check.urllib.request, "urlopen", lambda *_a, **_k: io.BytesIO(b'{"message": "limit"}')
    )
    update_check.check_now()
    assert update_check.available_update() is None


def test_offline_is_silent_and_keeps_what_was_known(monkeypatch):
    _answer(monkeypatch, "desktop-v0.2.0")
    update_check.check_now()

    def offline(*_a, **_k):
        raise OSError("no network")

    monkeypatch.setattr(update_check.urllib.request, "urlopen", offline)
    update_check.check_now()
    assert update_check.available_update() == "0.2.0"


def test_turning_it_off_stops_the_notice_and_the_check(monkeypatch):
    _answer(monkeypatch, "desktop-v0.2.0")
    update_check.check_now()
    update_check.set_checks_enabled(False)
    assert update_check.available_update() is None

    started: list[int] = []
    monkeypatch.setattr(update_check.sys, "frozen", True, raising=False)
    monkeypatch.setattr(update_check.time, "time", lambda: time.monotonic() + 1e12)
    monkeypatch.setattr(update_check.threading, "Thread", lambda **_k: started.append(1))
    update_check.start_daily_check()
    assert started == []


def test_it_asks_once_a_day_and_never_from_source(monkeypatch):
    started: list[str] = []

    class FakeThread:
        def __init__(self, **kwargs):
            pass

        def start(self):
            started.append("check")

    monkeypatch.setattr(update_check.threading, "Thread", FakeThread)
    update_check.start_daily_check()
    assert started == []

    monkeypatch.setattr(update_check.sys, "frozen", True, raising=False)
    update_check.start_daily_check()
    update_check.start_daily_check()
    assert started == ["check"]
