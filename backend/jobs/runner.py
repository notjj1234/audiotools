"""Pipeline and isolation job runners."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
import zipfile
from pathlib import Path

from backend.config import settings
from backend.contracts import JobKind, JobStatus
from backend.jobs import single_flight
from backend.jobs.manager import JobManager
from audio_to_tab.isolate import IsolateConfig, isolate_timeout_multiplier, separate_stems
from audio_to_tab.pipeline import PipelineConfig, run_pipeline

logger = logging.getLogger(__name__)


def _public_job_error(exc: BaseException) -> str:
    if settings.env != "production":
        return str(exc)
    return "Job failed"


async def run_job_async(job_manager: JobManager, job_id: str) -> None:
    try:
        await _run_job_async(job_manager, job_id)
    finally:
        if settings.single_flight_jobs:
            single_flight.release()


async def _run_job_async(job_manager: JobManager, job_id: str) -> None:
    job = job_manager.get(job_id)
    if not job:
        return

    if job.kind == JobKind.isolate:
        await _run_isolate_job_async(job_manager, job_id)
        return

    if job_manager.is_cancel_requested(job_id):
        job_manager.set_cancelled(job_id)
        await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
        return

    await job_manager.emit(job_id, "pending", "Job queued", JobStatus.running)
    output_dir = job_manager.job_output_dir(job_id)
    loop = asyncio.get_running_loop()

    async def emit_progress(stage: str, message: str) -> None:
        if job_manager.is_cancel_requested(job_id):
            raise asyncio.CancelledError("cancel requested")
        await job_manager.emit(job_id, stage, message, JobStatus.running)

    def sync_progress(stage: str, message: str) -> None:
        future = asyncio.run_coroutine_threadsafe(emit_progress(stage, message), loop)
        future.result(timeout=60)

    upload_path = job_manager.materialize_upload(job)
    timeout = settings.job_timeout_for_quality(job.demucs_quality)

    try:
        config = PipelineConfig(
            separate_stems=job.separate_stems,
            max_duration_sec=job.max_duration_sec,
            title=job.title,
            mix_aware_filtering=job.mix_aware_filtering,
            tempo_bpm_override=job.tempo_bpm_override,
            onset_threshold=job.onset_threshold,
            frame_threshold=job.frame_threshold,
            demucs_quality=job.demucs_quality,
            demucs_device=job.demucs_device,
            model=job.isolate_model or "htdemucs_6s",
            guitar_refine=job.isolate_guitar_refine,
            guitar_checkpoint=job.isolate_guitar_checkpoint,
            low_end_restore_db=job.low_end_restore_db,
            sub_bass_debleed=job.sub_bass_debleed,
        )

        artifacts = await asyncio.wait_for(
            loop.run_in_executor(
                None,
                lambda: run_pipeline(
                    audio_path=upload_path,
                    youtube_url=job.youtube_url,
                    output_dir=output_dir,
                    config=config,
                    on_progress=sync_progress,
                ),
            ),
            timeout=timeout,
        )

        if job_manager.is_cancel_requested(job_id):
            job_manager.set_cancelled(job_id)
            await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
            return

        artifact_map = {k: str(v) for k, v in artifacts.items()}
        job_manager.set_artifacts(job_id, artifact_map)
        job_manager.set_succeeded(job_id)
        await job_manager.emit(job_id, "done", "Complete", JobStatus.succeeded)
    except asyncio.CancelledError:
        job_manager.set_cancelled(job_id)
        await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
    except asyncio.TimeoutError:
        job_manager.set_failed(job_id, "Job timed out")
        await job_manager.emit(job_id, "error", "Job timed out", JobStatus.failed)
    except Exception as exc:
        logger.exception("Tab job %s failed", job_id)
        message = _public_job_error(exc)
        job_manager.set_failed(job_id, message)
        await job_manager.emit(job_id, "error", message, JobStatus.failed)


async def run_isolate_job_async(job_manager: JobManager, job_id: str) -> None:
    """Public entry used by arq worker; serializes Demucs via single-flight when needed."""
    serialize = bool(settings.single_flight_jobs or not settings.use_worker)
    acquired = False
    try:
        if serialize:
            while not single_flight.try_acquire():
                if job_manager.is_cancel_requested(job_id):
                    job_manager.set_cancelled(job_id)
                    await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
                    return
                await asyncio.sleep(0.5)
            acquired = True
        await _run_isolate_job_async(job_manager, job_id)
    finally:
        if acquired:
            single_flight.release()


async def _run_isolate_job_async(job_manager: JobManager, job_id: str) -> None:
    job = job_manager.get(job_id)
    if not job:
        return

    if job_manager.is_cancel_requested(job_id):
        job_manager.set_cancelled(job_id)
        await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
        return

    await job_manager.emit(job_id, "pending", "Isolation job queued", JobStatus.running)
    output_dir = job_manager.job_output_dir(job_id)
    loop = asyncio.get_running_loop()
    upload_path = job_manager.materialize_upload(job)
    if not upload_path:
        job_manager.set_failed(job_id, "Upload missing")
        await job_manager.emit(job_id, "error", "Upload missing", JobStatus.failed)
        return

    _STAGE_BOUNDS: dict[str, tuple[float, float]] = {
        "ingest": (0.01, 0.05),
        "separate": (0.05, 0.85 if not job.isolate_guitar_refine else 0.75),
        "collect": (0.85 if not job.isolate_guitar_refine else 0.75, 0.88 if not job.isolate_guitar_refine else 0.78),
        "guitar_refine": (0.78, 0.92),
        "bass_bleed": (0.92, 0.95),
        "guitar_split": (0.95, 0.98),
        "presence": (0.98, 0.99),
        "done": (1.0, 1.0),
    }
    progress_state = {"max_pct": 0.0, "last_emit": 0.0, "last_phase": ""}

    async def emit_progress(
        stage: str, message: str, *, percent: float | None = None
    ) -> None:
        if job_manager.is_cancel_requested(job_id):
            raise asyncio.CancelledError("cancel requested")
        await job_manager.emit(
            job_id, stage, message, JobStatus.running, percent=percent
        )

    def sync_progress(stage: str, message: str) -> None:
        lo, _hi = _STAGE_BOUNDS.get(stage, (progress_state["max_pct"], progress_state["max_pct"]))
        pct = max(progress_state["max_pct"], lo)
        progress_state["max_pct"] = pct
        progress_state["last_emit"] = time.monotonic()
        future = asyncio.run_coroutine_threadsafe(
            emit_progress(stage, message, percent=pct), loop
        )
        future.result(timeout=60)

    def sync_stage_progress(
        stage: str,
        fraction: float,
        units_done: int | None,
        units_total: int | None,
        phase: str,
    ) -> None:
        now = time.monotonic()
        is_milestone = (
            phase != progress_state["last_phase"]
            or units_done == 1
            or (units_done is not None and units_total is not None and units_done >= units_total)
        )
        if not is_milestone and (now - progress_state["last_emit"]) < 0.5:
            return
        progress_state["last_phase"] = phase
        progress_state["last_emit"] = now
        lo, hi = _STAGE_BOUNDS.get(stage, (0.05, 0.85))
        frac = min(1.0, max(0.0, float(fraction)))
        pct = max(progress_state["max_pct"], lo + (hi - lo) * frac)
        progress_state["max_pct"] = pct
        if units_done and units_total:
            prefix = (
                "pass 1 of 2 · "
                if phase == "pass1"
                else "pass 2 of 2 · "
                if phase == "pass2"
                else ""
            )
            msg = f"Working normally · {prefix}chunk {units_done} of {units_total}"
        elif phase == "loading":
            msg = "Loading separation model — larger songs take a moment to start"
        elif phase == "saving":
            msg = "Saving separated tracks…"
        else:
            msg = "Working normally"
        future = asyncio.run_coroutine_threadsafe(
            emit_progress(stage, msg, percent=pct), loop
        )
        future.result(timeout=60)

    timeout = settings.job_timeout_for_quality(job.isolate_quality)
    timeout *= isolate_timeout_multiplier(
        model=job.isolate_model,
        two_pass=job.isolate_two_pass,
        guitar_refine=job.isolate_guitar_refine,
    )

    try:
        config = IsolateConfig(
            model=job.isolate_model,
            quality=job.isolate_quality,
            device=job.isolate_device,
            start_sec=job.isolate_start_sec,
            max_duration_sec=job.max_duration_sec,
            two_stems=job.isolate_two_stems,
            lead_rhythm=job.isolate_lead_rhythm or job.isolate_dual_guitar,
            lead_rhythm_mode=job.isolate_lead_rhythm_mode,
            guitar_checkpoint=job.isolate_guitar_checkpoint,
            two_pass=job.isolate_two_pass,
            guitar_refine=job.isolate_guitar_refine,
            emit_stems=tuple(job.isolate_emit_stems) if job.isolate_emit_stems else None,
            fold_other_into_guitar=job.isolate_fold_other_into_guitar,
            fold_other_mode=job.isolate_fold_other_mode,
            low_end_restore_db=job.low_end_restore_db,
            sub_bass_debleed=job.sub_bass_debleed,
        )

        def _run_sep():
            sep_kwargs = {
                "audio_path": upload_path,
                "output_dir": output_dir,
                "config": config,
                "on_progress": sync_progress,
            }
            sig = inspect.signature(separate_stems)
            if "on_stage_progress" in sig.parameters or any(
                p.kind is inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            ):
                sep_kwargs["on_stage_progress"] = sync_stage_progress
            return separate_stems(**sep_kwargs)

        artifacts = await asyncio.wait_for(
            loop.run_in_executor(None, _run_sep),
            timeout=timeout,
        )

        if job_manager.is_cancel_requested(job_id):
            job_manager.set_cancelled(job_id)
            await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
            return

        artifact_map = {k: str(v) for k, v in artifacts.items()}

        zip_path = output_dir / "stems.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, path in artifacts.items():
                if name == "debug_telemetry_bundle":
                    continue
                p = Path(path)
                arc = p.name if p.suffix else f"{name}.wav"
                zf.write(p, arcname=arc)
        artifact_map["zip"] = str(zip_path)

        job_manager.set_artifacts(job_id, artifact_map)
        job_manager.set_succeeded(job_id)
        await job_manager.emit(job_id, "done", "Complete", JobStatus.succeeded)
    except asyncio.CancelledError:
        job_manager.set_cancelled(job_id)
        await job_manager.emit(job_id, "cancelled", "Cancelled", JobStatus.cancelled)
    except asyncio.TimeoutError:
        job_manager.set_failed(job_id, "Job timed out")
        await job_manager.emit(job_id, "error", "Job timed out", JobStatus.failed)
    except Exception as exc:
        logger.exception("Isolate job %s failed", job_id)
        message = _public_job_error(exc)
        job_manager.set_failed(job_id, message)
        await job_manager.emit(job_id, "error", message, JobStatus.failed)
