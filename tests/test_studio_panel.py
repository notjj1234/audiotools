"""Song studio: trims name real tracks, and Master works on the saved mix."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def run_dir(tmp_path: Path) -> Path:
    run = tmp_path / "run"
    run.mkdir()
    artifacts = {}
    for name in ("vocals", "lead_guitar", "metronome"):
        (run / f"{name}.wav").write_bytes(b"RIFF")
        artifacts[name] = str(run / f"{name}.wav")
    artifacts["bass"] = str(run / "bass.wav")  # Listed, but its file is gone.
    artifacts["analysis"] = str(run / "analysis.json")
    (run / "analysis.json").write_text("{}", encoding="utf-8")
    (run / "meta.json").write_text(json.dumps({"artifacts": artifacts}), encoding="utf-8")
    return run


def _studio(run: Path) -> AppTest:
    def script(path: str):
        from pathlib import Path

        from ui.studio_panel import render_song_studio

        render_song_studio(Path(path))

    at = AppTest.from_function(script, kwargs={"path": str(run)}).run()
    assert not at.exception
    return at


def _saved_trims(run: Path) -> dict:
    path = run / "project.json"
    return json.loads(path.read_text(encoding="utf-8")).get("stem_trims") or {} if path.is_file() else {}


def test_trim_picks_from_the_songs_own_tracks(run_dir: Path):
    at = _studio(run_dir)
    track = at.selectbox(key=f"trim_name_{run_dir.name}")
    assert track.options == ["Vocals", "Lead Guitar", "Metronome"]


def test_trim_needs_an_end_after_its_start_and_can_be_removed(run_dir: Path):
    at = _studio(run_dir)
    at.button(key=f"trim_save_{run_dir.name}").click().run()
    assert _saved_trims(run_dir) == {}
    assert len(at.toast) == 1
    at.selectbox(key=f"trim_name_{run_dir.name}").select("lead_guitar")
    at.number_input(key=f"trim_start_{run_dir.name}").set_value(1.5)
    at.number_input(key=f"trim_end_{run_dir.name}").set_value(8.0).run()
    at.button(key=f"trim_save_{run_dir.name}").click().run()
    assert _saved_trims(run_dir) == {"lead_guitar": {"start": 1.5, "end": 8.0}}

    at.button(key=f"trim_remove_{run_dir.name}_lead_guitar").click().run()
    assert not at.exception
    assert _saved_trims(run_dir) == {}


def test_master_uses_the_saved_mix_never_the_first_stem(run_dir: Path, monkeypatch):
    from ui import studio_panel

    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(studio_panel, "peak_master", lambda src, dest: calls.append((src.name, dest.name)))
    at = _studio(run_dir)
    at.button(key=f"master_{run_dir.name}").click().run()
    assert calls == []
    assert any("Save current mix" in c.value for c in at.caption)

    (run_dir / "current_mix.wav").write_bytes(b"RIFF")
    at.button(key=f"master_{run_dir.name}").click().run()
    assert calls == [("current_mix.wav", "master.wav")]
