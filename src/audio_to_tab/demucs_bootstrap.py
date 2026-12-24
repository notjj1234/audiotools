"""Run Demucs with a soundfile-backed WAV writer.

Why this exists
---------------
``torchaudio>=2.9`` delegates ``torchaudio.save`` to ``torchcodec``.  TorchCodec
ships prebuilt libraries for FFmpeg 4-8; with FFmpeg 9 installed (Homebrew in
2026) saving a stem raises ``Could not load libtorchcodec`` *after* the model has
already finished separating.  Demucs only writes WAV files, so we replace its
writer with ``soundfile`` (already a project dependency via librosa) instead of
pinning FFmpeg or adding another dependency.

Used by ``audio_to_tab.separate`` for both the subprocess CLI path and the
frozen in-process path.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

import numpy as np

PROGRESS_PREFIX = "[ATT_PROGRESS]"
_ATT_PROGRESS_RE = re.compile(r"\[ATT_PROGRESS\]\s+done=(\d+)\s+total=(\d+)")
# Fallback parser for Demucs' stock tqdm bar (e.g. "25%|...| 35.0/140.0 [...]").
_TQDM_FRAC_RE = re.compile(
    r"(\d{1,3})%\|[^|]*\|\s*([0-9]+(?:\.[0-9]+)?)/([0-9]+(?:\.[0-9]+)?)"
)


def parse_demucs_progress_line(line: str) -> tuple[int, int] | None:
    """Parse ``(done, total)`` chunk progress from a Demucs stderr line."""
    text = (line or "").strip()
    if not text:
        return None
    m = _ATT_PROGRESS_RE.search(text)
    if m:
        done = int(m.group(1))
        total = int(m.group(2))
        if total > 0:
            return min(done, total), total
        return None
    m = _TQDM_FRAC_RE.search(text)
    if m:
        done_f = float(m.group(2))
        total_f = float(m.group(3))
        if total_f > 0:
            done_i = max(0, round(done_f))
            total_i = max(1, round(total_f))
            return min(done_i, total_i), total_i
    return None


def _emit_stderr_progress(done: int, total: int) -> None:
    with suppress(OSError):
        sys.stderr.write(f"{PROGRESS_PREFIX} done={done} total={total}\n")
        sys.stderr.flush()


@contextmanager
def demucs_progress_hook(
    callback: Callable[[int, int], None] | None = None,
    *,
    suppress_tqdm: bool = False,
) -> Iterator[None]:
    """Wrap ``demucs.apply.apply_model`` + ``tqdm`` to report whole-job chunk counts.

    A ``BagOfModels`` or ``--shifts > 1`` runs multiple inner chunk loops. Tracking
    the outer model/shift count here turns them into one monotonic ``done/total``
    series across the entire separation instead of resetting to 0% on each pass.
    """
    import demucs.apply as demucs_apply

    emit = callback or _emit_stderr_progress
    orig_apply = demucs_apply.apply_model
    orig_tqdm = demucs_apply.tqdm.tqdm
    state = {"depth": 0, "passes": 1, "completed_passes": 0, "last_pass_total": 0}

    def wrapped_apply(model: Any, mix: Any, *args: Any, **kwargs: Any) -> Any:
        is_root = state["depth"] == 0
        if is_root:
            sub_models = len(getattr(model, "models", [model])) or 1
            shifts = kwargs.get("shifts", args[0] if args else 1)
            try:
                shift_passes = max(1, int(shifts)) if shifts else 1
            except (TypeError, ValueError):
                shift_passes = 1
            state["passes"] = max(1, sub_models * shift_passes)
            state["completed_passes"] = 0
            state["last_pass_total"] = 0
        state["depth"] += 1
        try:
            return orig_apply(model, mix, *args, **kwargs)
        finally:
            state["depth"] -= 1

    def wrapped_tqdm(iterable: Any = None, *args: Any, **kwargs: Any) -> Any:
        items = list(iterable) if iterable is not None else []
        pass_total = len(items)
        if pass_total <= 0:
            return iter(items)
        state["last_pass_total"] = pass_total
        passes = max(1, int(state["passes"]))
        overall_total = pass_total * passes
        pass_offset = int(state["completed_passes"]) * pass_total
        inner = (
            iter(items)
            if suppress_tqdm
            else orig_tqdm(items, *args, **kwargs)
        )

        def _gen() -> Iterator[Any]:
            for idx, item in enumerate(inner, start=1):
                yield item
                with suppress(Exception):
                    emit(min(pass_offset + idx, overall_total), overall_total)
            state["completed_passes"] += 1

        return _gen()

    demucs_apply.apply_model = wrapped_apply  # type: ignore[assignment]
    demucs_apply.tqdm.tqdm = wrapped_tqdm  # type: ignore[assignment]
    with suppress(ImportError):
        import demucs.separate as demucs_separate

        orig_sep_apply = getattr(demucs_separate, "apply_model", None)
        if orig_sep_apply is orig_apply:
            demucs_separate.apply_model = wrapped_apply  # type: ignore[assignment]
    try:
        yield
    finally:
        demucs_apply.apply_model = orig_apply  # type: ignore[assignment]
        demucs_apply.tqdm.tqdm = orig_tqdm  # type: ignore[assignment]
        with suppress(ImportError):
            import demucs.separate as demucs_separate

            if getattr(demucs_separate, "apply_model", None) is wrapped_apply:
                demucs_separate.apply_model = orig_apply  # type: ignore[assignment]


def save_audio(
    wav: Any,
    path: str | Path,
    samplerate: int,
    bitrate: int = 320,
    clip: str = "rescale",
    bits_per_sample: int = 16,
    as_float: bool = False,
    preset: int = 2,
) -> None:
    """Drop-in replacement for ``demucs.audio.save_audio`` using soundfile.

    ``demucs`` passes a ``(channels, samples)`` torch tensor.  ``soundfile``
    expects ``(samples, channels)``.  ``bitrate``/``preset`` only apply to the
    MP3 path in Demucs and are accepted for signature compatibility.
    """
    import soundfile as sf

    array = wav.detach().cpu().numpy() if hasattr(wav, "detach") else np.asarray(wav)
    array = np.asarray(array, dtype=np.float32)
    if array.ndim == 2:
        array = array.T
    elif array.ndim == 1:
        array = array[:, None]

    if clip == "rescale":
        peak = float(np.max(np.abs(array))) if array.size else 0.0
        if peak > 0:
            array = array / peak * 0.99
    elif clip == "clamp":
        array = np.clip(array, -1.0, 1.0)
    elif clip == "tanh":
        array = np.tanh(array)

    subtype = "FLOAT" if as_float else {16: "PCM_16", 24: "PCM_24", 32: "PCM_32"}.get(
        int(bits_per_sample), "PCM_16"
    )
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), array, int(samplerate), subtype=subtype)


def install_soundfile_writer() -> None:
    """Point Demucs' module-level ``save_audio`` references at soundfile."""
    import demucs.audio
    import demucs.separate

    demucs.audio.save_audio = save_audio  # type: ignore[assignment]
    demucs.separate.save_audio = save_audio  # type: ignore[assignment]


def main(argv: list[str] | None = None) -> None:
    """Entry point for ``python -m audio_to_tab.demucs_bootstrap``."""
    from demucs.separate import main as demucs_main

    install_soundfile_writer()
    sys.argv = ["demucs", *(argv if argv is not None else sys.argv[1:])]
    with demucs_progress_hook(suppress_tqdm=True):
        try:
            demucs_main()
        except SystemExit as exc:  # argparse / demucs uses SystemExit for errors
            if exc.code not in (0, None):
                raise


if __name__ == "__main__":
    main()
