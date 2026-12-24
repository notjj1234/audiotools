"""Tests for isolate media helpers (preview / cleanup)."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import soundfile as sf

from ui.media import (
    PREVIEW_SAMPLE_RATE,
    cleanup_mix_artifacts,
    ensure_mixer_audio_paths,
    ensure_region_preview_wav,
    media_mimetype_for_path,
    media_stamps,
    region_preview_cache_key,
    register_mixer_media,
    stem_media_urls,
    stems_changed_since,
)


def test_stems_changed_since_flags_only_rewritten_files(tmp_path: Path) -> None:
    vocals = tmp_path / "vocals.wav"
    click = tmp_path / "metronome.wav"
    vocals.write_bytes(b"v")
    click.write_bytes(b"c")
    stems = {"vocals": vocals, "metronome": click}
    stamps = media_stamps(stems)
    assert stems_changed_since(stems, stamps) == {}
    stamp = click.stat().st_mtime_ns + 1_000_000
    os.utime(click, ns=(stamp, stamp))
    assert stems_changed_since(stems, stamps) == {"metronome": click}
    assert stems_changed_since(stems, {}) == stems
    assert media_stamps({"gone": tmp_path / "missing.wav"}) == {"gone": -1}


def _write_tone(path: Path, seconds: float, sr: int = 44100) -> None:
    n = int(sr * seconds)
    t = np.linspace(0, seconds, n, endpoint=False)
    tone = (0.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    stereo = np.column_stack([tone, tone])
    sf.write(str(path), stereo, sr, subtype="PCM_16")


def test_cleanup_mix_artifacts(tmp_path: Path):
    (tmp_path / "_heard_mix_abc.wav").write_bytes(b"x")
    (tmp_path / "_heard_mix_def.wav").write_bytes(b"y")
    (tmp_path / "current_mix.wav").write_bytes(b"z")
    (tmp_path / "vocals.wav").write_bytes(b"keep")
    cleanup_mix_artifacts(tmp_path)
    assert not (tmp_path / "_heard_mix_abc.wav").exists()
    assert not (tmp_path / "_heard_mix_def.wav").exists()
    assert not (tmp_path / "current_mix.wav").exists()
    assert (tmp_path / "vocals.wav").exists()


def test_mixer_preview_rate_is_full_quality():
    assert PREVIEW_SAMPLE_RATE == 44100


def test_media_mimetype_keeps_pdf_a_pdf():
    assert media_mimetype_for_path(Path("transcription.pdf")) == "application/pdf"
    assert media_mimetype_for_path(Path("vocals.wav")) == "audio/wav"


def test_register_mixer_media_registers_both_url_sets(monkeypatch):
    from pathlib import Path

    calls: list[str] = []

    def fake_urls(paths, *, coord_prefix="isolate.mixer"):
        calls.append(coord_prefix)
        return {name: f"/media/{coord_prefix}/{name}" for name in paths}

    monkeypatch.setattr("ui.media.stem_media_urls", fake_urls)
    playback, downloads = register_mixer_media({"vocals": Path("v.wav")})
    assert playback == {"vocals": "/media/isolate.mixer/vocals"}
    assert downloads == {"vocals": "/media/isolate.download/vocals"}
    assert calls == ["isolate.mixer", "isolate.download"]


def test_stem_media_urls_cache_busts_metronome(tmp_path: Path, monkeypatch):
    coords: list[str] = []

    def fake_url(path, *, coordinates):
        coords.append(coordinates)
        return f"/media/{coordinates}"

    monkeypatch.setattr("ui.media.media_url_for_file", fake_url)
    metro = tmp_path / "metronome.wav"
    vocals = tmp_path / "vocals.wav"
    metro.write_bytes(b"metro")
    vocals.write_bytes(b"voc")
    urls = stem_media_urls({"metronome": metro, "vocals": vocals})
    assert "metronome" in urls
    metro_coord = next(c for c in coords if ".metronome" in c)
    voc_coord = next(c for c in coords if ".vocals" in c)
    assert str(metro.stat().st_mtime_ns) in metro_coord
    assert str(vocals.stat().st_mtime_ns) in voc_coord


def test_ensure_mixer_audio_paths_long_uses_original(tmp_path: Path):
    p = tmp_path / "vocals.wav"
    _write_tone(p, 200.0)
    out = ensure_mixer_audio_paths({"vocals": p})
    assert out["vocals"] == p
    assert not (tmp_path / "preview").exists()


def test_ensure_mixer_audio_paths_short_uses_original(tmp_path: Path):
    p = tmp_path / "vocals.wav"
    _write_tone(p, 2.0)
    out = ensure_mixer_audio_paths({"vocals": p})
    assert out["vocals"] == p


def test_region_preview_cache_key_includes_start_and_end():
    full = region_preview_cache_key("fpabc", 0.0, None)
    clip = region_preview_cache_key("fpabc", 10.0, 30.0)
    other = region_preview_cache_key("fpabc", 12.0, 30.0)
    assert full != clip
    assert clip != other
    assert "10" in clip or "10.0" in clip


def test_ensure_region_preview_wav_full_file_returns_source(tmp_path: Path):
    src = tmp_path / "song.wav"
    src.write_bytes(b"wav")
    out = ensure_region_preview_wav(
        src,
        start_sec=0.0,
        length_sec=None,
        fingerprint="fp1",
        cache_dir=tmp_path / "cache",
    )
    assert out == src


def test_ensure_region_preview_wav_trim_uses_ss_before_input(tmp_path: Path):
    src = tmp_path / "song.wav"
    src.write_bytes(b"wav")
    cache = tmp_path / "cache"
    seen: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        seen.append(list(cmd))
        Path(cmd[-1]).write_bytes(b"trimmed")
        return MagicMock(returncode=0)

    with patch("ui.media.shutil.which", return_value="/usr/bin/ffmpeg"), patch(
        "ui.media.subprocess.run", side_effect=fake_run
    ):
        out = ensure_region_preview_wav(
            src,
            start_sec=10.0,
            length_sec=30.0,
            fingerprint="fp1",
            cache_dir=cache,
        )

    assert out.exists()
    assert out != src
    cmd = seen[0]
    ss_idx = cmd.index("-ss")
    i_idx = cmd.index("-i")
    t_idx = cmd.index("-t")
    assert ss_idx < i_idx < t_idx
    assert cmd[ss_idx + 1] == "10.0"
    assert cmd[t_idx + 1] == "30.0"


class _FakeMediaMgr:
    def __init__(self) -> None:
        self.added: list[tuple[object, str]] = []

    def add(self, path_or_data, mimetype, coordinates, file_name=None):
        self.added.append((path_or_data, coordinates))
        return f"/media/{coordinates}"


def _fake_runtime(monkeypatch) -> _FakeMediaMgr:
    mgr = _FakeMediaMgr()
    runtime = MagicMock()
    runtime.media_file_mgr = mgr
    monkeypatch.setattr("streamlit.runtime.get_instance", lambda: runtime)
    return mgr


def test_mixer_media_reads_each_stem_once_for_both_url_sets(tmp_path: Path, monkeypatch):
    """Streamlit copies the whole file on each add(); every full rerun registered each
    43 MB stem twice (~0.11 s per rerun for a song)."""
    from ui import media

    mgr = _fake_runtime(monkeypatch)
    vocals = tmp_path / "vocals.wav"
    vocals.write_bytes(b"v" * 4096)
    reads: list[str] = []
    real = media._read_file

    def counting(path: str) -> bytes:
        reads.append(path)
        return real(path)

    monkeypatch.setattr(media, "_read_file", counting)
    playback, downloads = register_mixer_media({"vocals": vocals}, keep_bytes=False)
    assert set(playback) == set(downloads) == {"vocals"}
    assert len(reads) == 1
    first, second = (data for data, _ in mgr.added)
    assert isinstance(first, bytes) and first is second
    # Not kept: the next run reads again and nothing stays behind.
    register_mixer_media({"vocals": vocals}, keep_bytes=False)
    assert len(reads) == 2
    assert media._held_bytes == {}


def test_mixer_media_keeps_only_the_latest_stems_between_runs(tmp_path: Path, monkeypatch):
    from ui import media

    _fake_runtime(monkeypatch)
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    a.write_bytes(b"a" * 4096)
    b.write_bytes(b"b" * 4096)
    reads: list[str] = []
    real = media._read_file
    monkeypatch.setattr(media, "_read_file", lambda p: reads.append(p) or real(p))
    register_mixer_media({"vocals": a}, keep_bytes=True)
    register_mixer_media({"vocals": a}, keep_bytes=True)
    assert len(reads) == 1
    a.write_bytes(b"A" * 4096)
    os.utime(a, ns=(1, 1))
    register_mixer_media({"vocals": a}, keep_bytes=True)
    assert len(reads) == 2
    register_mixer_media({"bass": b}, keep_bytes=True)
    assert [Path(p).name for p in media._held_bytes] == ["b.wav"]
    media._held_bytes.clear()


def test_other_media_still_registers_by_path(tmp_path: Path, monkeypatch):
    mgr = _fake_runtime(monkeypatch)
    pdf = tmp_path / "tab.pdf"
    pdf.write_bytes(b"%PDF")
    from ui.media import media_url_for_file

    media_url_for_file(pdf, coordinates="tab")
    assert mgr.added == [(str(pdf.resolve()), "tab")]
