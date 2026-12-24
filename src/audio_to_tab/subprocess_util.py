"""Subprocess helpers for desktop and CLI paths."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import suppress


class JobAborted(Exception):
    """Raised when isolation should stop between pipeline stages (stop/pause)."""


def subprocess_run_kwargs() -> dict:
    """Extra kwargs for ``subprocess.run`` / ``Popen`` on Windows.

    ffmpeg and ffprobe are console executables; without ``CREATE_NO_WINDOW`` a
    frozen ``console=False`` app briefly flashes a terminal on every call.
    """
    if sys.platform.startswith("win"):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if flags:
            return {"creationflags": flags}
    return {}


def _stop_process(proc: subprocess.Popen, *, kill: bool = False) -> None:
    try:
        proc.terminate()
    except OSError:
        return
    if kill:
        return
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        with suppress(OSError):
            proc.kill()
        proc.wait()


def _drain_stream(
    stream,
    chunks: list[str],
    on_line: Callable[[str], None] | None = None,
) -> None:
    """Read ``stream`` incrementally, splitting on ``\\r`` and ``\\n`` for live callbacks."""
    if stream is None:
        return
    buf: list[str] = []
    try:
        while True:
            ch = stream.read(1)
            if not ch:
                break
            chunks.append(ch)
            if on_line is not None:
                if ch in ("\r", "\n"):
                    line = "".join(buf)
                    buf.clear()
                    if line:
                        with suppress(Exception):
                            on_line(line)
                else:
                    buf.append(ch)
        if on_line is not None and buf:
            with suppress(Exception):
                on_line("".join(buf))
    finally:
        with suppress(OSError):
            stream.close()


def run_process(
    command: list[str],
    *,
    should_abort: Callable[[], bool] | None = None,
    timeout_sec: float | None = None,
    poll_interval: float = 0.5,
    on_stderr_line: Callable[[str], None] | None = None,
    **kwargs,
):
    """Run ``command`` with a Popen handle the abort path can terminate.

    Polls on ``communicate(timeout=...)`` so a ``should_abort()`` callback is
    honored mid-run (the child is terminated before ``JobAborted`` is raised)
    and an optional ``timeout_sec`` cap kills a hung child. Returns a
    ``subprocess.CompletedProcess`` like ``subprocess.run`` (accepts the same
    ``capture_output`` / ``text`` / ``creationflags`` kwargs).

    When ``on_stderr_line`` is set alongside ``text=True`` and a piped stderr,
    stderr is streamed line-by-line (splitting on both ``\\r`` and ``\\n``) so
    long-running children like Demucs can report live chunk progress while still
    returning complete ``stdout`` / ``stderr`` on ``CompletedProcess``.
    """
    if kwargs.pop("capture_output", False):
        kwargs.setdefault("stdout", subprocess.PIPE)
        kwargs.setdefault("stderr", subprocess.PIPE)
    proc = subprocess.Popen(command, **kwargs)
    started = time.monotonic()

    if on_stderr_line is not None and kwargs.get("text") and proc.stderr is not None:
        stdout_chunks: list[str] = []
        stderr_chunks: list[str] = []
        t_err = threading.Thread(
            target=_drain_stream,
            args=(proc.stderr, stderr_chunks, on_stderr_line),
            daemon=True,
        )
        t_out = (
            threading.Thread(
                target=_drain_stream,
                args=(proc.stdout, stdout_chunks, None),
                daemon=True,
            )
            if proc.stdout is not None
            else None
        )
        t_err.start()
        if t_out is not None:
            t_out.start()
        try:
            while True:
                if should_abort is not None and should_abort():
                    raise JobAborted("Job aborted")
                if timeout_sec is not None and time.monotonic() - started > timeout_sec:
                    raise subprocess.TimeoutExpired(cmd=command, timeout=timeout_sec)
                if proc.poll() is not None:
                    break
                try:
                    proc.wait(timeout=poll_interval)
                    break
                except subprocess.TimeoutExpired:
                    continue
            t_err.join(timeout=2.0)
            if t_out is not None:
                t_out.join(timeout=2.0)
            return subprocess.CompletedProcess(
                proc.args,
                proc.returncode,
                "".join(stdout_chunks) if proc.stdout is not None else None,
                "".join(stderr_chunks),
            )
        except subprocess.TimeoutExpired:
            _stop_process(proc)
            t_err.join(timeout=1.0)
            if t_out is not None:
                t_out.join(timeout=1.0)
            raise
        except BaseException:
            if proc.poll() is None:
                _stop_process(proc)
            t_err.join(timeout=1.0)
            if t_out is not None:
                t_out.join(timeout=1.0)
            raise

    try:
        while True:
            if should_abort is not None and should_abort():
                raise JobAborted("Job aborted")
            if timeout_sec is not None and time.monotonic() - started > timeout_sec:
                raise subprocess.TimeoutExpired(cmd=command, timeout=timeout_sec)
            try:
                stdout, stderr = proc.communicate(timeout=poll_interval)
                return subprocess.CompletedProcess(proc.args, proc.returncode, stdout, stderr)
            except subprocess.TimeoutExpired:
                continue
    except subprocess.TimeoutExpired:
        _stop_process(proc)
        raise
    except BaseException:
        if proc.poll() is None:
            _stop_process(proc)
        raise
