"""Media URL registration, preview encode, and mix-file cleanup for the isolate UI."""

from __future__ import annotations

import hashlib
import mimetypes
import os
import shutil
import subprocess
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from audio_to_tab.subprocess_util import subprocess_run_kwargs

PREVIEW_SAMPLE_RATE = 44100

# Streamlit's add() reads and copies the whole file on every call, and each full
# rerun registers every stem twice (playback + download): ~0.11 s per rerun for one
# song. Inside register_mixer_media each stem is read once; with keep_bytes the
# latest stems stay for the next rerun (Streamlit holds the same bytes object while
# they are on screen, so that costs no second copy).
_held_bytes: dict[str, tuple[tuple[int, int], bytes]] = {}
_held_lock = threading.Lock()
_reuse = threading.local()


def _read_file(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _reused_bytes(resolved: str) -> bytes:
    st = os.stat(resolved)
    stamp = (st.st_mtime_ns, st.st_size)
    with _held_lock:
        hit = _held_bytes.get(resolved)
    if hit is not None and hit[0] == stamp:
        data = hit[1]
    else:
        data = _read_file(resolved)
        with _held_lock:
            _held_bytes[resolved] = (stamp, data)
    _reuse.used.add(resolved)
    return data


@contextmanager
def _reusing_reads(*, keep: bool) -> Iterator[None]:
    _reuse.used = set()
    try:
        yield
    finally:
        used, _reuse.used = _reuse.used, None
        with _held_lock:
            for path in [p for p in _held_bytes if not keep or p not in used]:
                del _held_bytes[path]


def cleanup_mix_artifacts(run_dir: Path) -> None:
    """Remove leftover heard-mix and export mix files from a run directory."""
    if not run_dir.is_dir():
        return
    for path in run_dir.glob("_heard_mix_*.wav"):
        path.unlink(missing_ok=True)
    current = run_dir / "current_mix.wav"
    if current.exists():
        current.unlink(missing_ok=True)


def ensure_mixer_audio_paths(stem_paths: dict[str, Path]) -> dict[str, Path]:
    """
    Return paths suitable for the browser mixer.

    Always uses the original stem WAVs (44.1 kHz). Downsampled 22.05 kHz
    previews stripped high end; do not bring them back.
    """
    return dict(stem_paths)


def media_mimetype_for_path(path: Path) -> str:
    """Pick the MIME type Streamlit uses to build the media URL suffix."""
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return "application/pdf"
    if suffix in {".wav", ".wave"}:
        return "audio/wav"
    return mimetypes.guess_type(Path(path).name)[0] or "application/octet-stream"


def media_url_for_file(path: Path, *, coordinates: str) -> str:
    """
    Register a file with Streamlit's media manager and return a browser-fetchable URL.

    Must be called during an active Streamlit script run.
    """
    from streamlit.runtime import get_instance

    runtime = get_instance()
    if runtime is None:
        raise RuntimeError("Streamlit runtime is not available")
    resolved = str(path.resolve())
    reusing = getattr(_reuse, "used", None) is not None
    return runtime.media_file_mgr.add(
        _reused_bytes(resolved) if reusing else resolved,
        media_mimetype_for_path(path),
        coordinates,
        file_name=path.name,
    )


def stem_media_urls(stem_paths: dict[str, Path], *, coord_prefix: str = "isolate.mixer") -> dict[str, str]:
    """Register each stem and return ``{stem_id: media_url}``."""
    urls: dict[str, str] = {}
    for i, (name, path) in enumerate(sorted(stem_paths.items())):
        try:
            stamp = f".{Path(path).stat().st_mtime_ns}"
        except OSError:
            stamp = ""
        urls[name] = media_url_for_file(
            path, coordinates=f"{coord_prefix}.{i}.{name}{stamp}"
        )
    return urls


def media_stamps(stem_paths: dict[str, Path]) -> dict[str, int]:
    """``{stem_id: mtime_ns}``; -1 for a file that cannot be stat'ed."""
    stamps: dict[str, int] = {}
    for name, path in stem_paths.items():
        try:
            stamps[name] = Path(path).stat().st_mtime_ns
        except OSError:
            stamps[name] = -1
    return stamps


def stems_changed_since(
    stem_paths: dict[str, Path], registered: dict[str, int]
) -> dict[str, Path]:
    """Stems whose file changed after ``registered`` stamps were taken.

    Registering a path makes Streamlit read and hash the whole file, so a
    fragment pass re-registers only what really changed (a rebaked click).
    """
    current = media_stamps(stem_paths)
    return {
        name: path
        for name, path in stem_paths.items()
        if registered.get(name) != current[name]
    }


def register_mixer_media(
    stem_paths: dict[str, Path], *, keep_bytes: bool = False
) -> tuple[dict[str, str], dict[str, str]]:
    """Register playback + download stem URLs during the full page run.

    Registration must happen outside the ``@st.fragment``: fragment-scoped media
    registrations can be GC'd on a later full/fragment rerun, which makes stems
    intermittently fail to load in the mixer. Returning the URLs lets callers
    pass them into the fragment.

    Each stem file is read once for both sets; ``keep_bytes`` keeps these stems'
    bytes for the next rerun (and drops any others).
    """
    with _reusing_reads(keep=keep_bytes):
        return (
            stem_media_urls(stem_paths),
            stem_media_urls(stem_paths, coord_prefix="isolate.download"),
        )


def region_preview_cache_key(
    fingerprint: str, start_sec: float, length_sec: float | None
) -> str:
    """Stable cache id: source fingerprint plus start/end (or full)."""
    digest = hashlib.sha256(fingerprint.encode("utf-8", errors="replace")).hexdigest()[:16]
    if length_sec is None:
        return f"{digest}_full"
    return f"{digest}_{float(start_sec):.3f}_{float(length_sec):.3f}"


def ensure_region_preview_wav(
    src: Path,
    *,
    start_sec: float,
    length_sec: float | None,
    fingerprint: str,
    cache_dir: Path,
) -> Path:
    """Return a wav whose duration is the isolate section, or ``src`` for a full file.

    Does not read the source into Python. Uses ffmpeg ``-ss`` before ``-i``.
    """
    if (length_sec is None or length_sec <= 0) and start_sec <= 0:
        return src
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / f"{region_preview_cache_key(fingerprint, start_sec, length_sec)}.wav"
    try:
        if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
            return dest
    except OSError:
        pass
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return src
    cmd: list[str] = [
        ffmpeg,
        "-y",
        "-ss",
        str(float(start_sec)),
        "-i",
        str(src),
    ]
    if length_sec is not None and length_sec > 0:
        cmd.extend(["-t", str(float(length_sec))])
    cmd.extend(["-ac", "2", "-ar", str(PREVIEW_SAMPLE_RATE), str(dest)])
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        **subprocess_run_kwargs(),
    )
    if result.returncode == 0 and dest.exists():
        return dest
    return src
