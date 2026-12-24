"""Smoke tests for the live stem mixer Streamlit component packaging."""

from __future__ import annotations

import inspect
from pathlib import Path


def test_stem_mixer_build_present():
    from ui.stem_mixer_component import mixer_build_is_complete

    build = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "build"
    )
    assert mixer_build_is_complete(build), (
        "Mixer frontend is incomplete. Run scripts/dev.ps1 mixer-build "
        "(or npm run build in ui/stem_mixer_component/frontend)"
    )


def test_mixer_build_is_complete_rejects_html_without_assets(tmp_path):
    from ui.stem_mixer_component import mixer_build_is_complete

    (tmp_path / "index.html").write_text(
        '<script type="module" src="./assets/index-missing.js"></script>',
        encoding="utf-8",
    )
    assert mixer_build_is_complete(tmp_path) is False


def test_stem_mixer_import():
    from ui.stem_mixer_component import component_build_available, stem_mixer

    assert component_build_available()
    assert callable(stem_mixer)


def test_stem_mixer_accepts_track_title():
    from ui.stem_mixer_component import stem_mixer

    params = inspect.signature(stem_mixer).parameters
    assert "track_title" in params
    assert params["track_title"].default == ""


def test_stem_mixer_accepts_master_volume():
    from ui.stem_mixer_component import stem_mixer

    params = inspect.signature(stem_mixer).parameters
    assert "initial_master_volume_db" in params
    assert params["initial_master_volume_db"].default == 0.0


def test_stem_mixer_accepts_metronome():
    from ui.stem_mixer_component import stem_mixer

    params = inspect.signature(stem_mixer).parameters
    assert "metronome" in params
    assert params["metronome"].default is None


def _mixer_main_ts() -> str:
    return (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "main.ts"
    ).read_text(encoding="utf-8")


def test_capo_and_chord_edit_rules():
    import json
    import subprocess

    analysis = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "analysis.ts"
    )
    frontend = analysis.parents[1]
    script = r"""
const ts = require("typescript");
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const out = ts.transpileModule(src, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText;
const module = { exports: {} };
const load = new Function("exports", "module", out + "\nreturn module.exports;");
const api = load(module.exports, module);
const result = {
  diagram: api.capoDiagramSymbol("G", 2),
  minor: api.capoDiagramSymbol("Am", 2),
  slash: api.capoDiagramSymbol("G/B", 2),
  same: api.capoDiagramSymbol("G", 0),
  label: api.capoLabel(2),
  zero: api.capoLabel(0),
  edited: api.replaceChordSymbol("C", "D:min"),
  rejected: api.replaceChordSymbol("C", "nope"),
};
if (typeof api.capoDiagramSymbol !== "function") process.exit(2);
process.stdout.write(JSON.stringify(result));
"""
    run = subprocess.run(
        ["node", "-e", script, str(analysis)],
        cwd=frontend,
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result == {
        "diagram": "F",
        "minor": "Gm",
        "slash": "F/A",
        "same": "G",
        "label": "Capo 2",
        "zero": "No capo",
        "edited": "Dm",
        "rejected": None,
    }


def test_chord_chip_is_editable_and_capo_has_a_control():
    text = _mixer_main_ts()
    assert 'class="chord-chip-symbol"' in text
    assert "<input" in text[text.find("chord-chip-symbol") - 80 : text.find("chord-chip-symbol")]
    assert 'id="chord-capo"' in text
    assert "capoDiagramSymbol" in text
    assert "No capo" in text


def test_stem_meter_follows_fader_gain_and_playhead():
    text = _mixer_main_ts()
    level = text[text.find("function stemMeterLevel") : text.find("function meterSampleIndex")]
    assert "function stemMeterLevel(" in level
    assert "* gain" in level
    apply = text[text.find("function applyStateGains") : text.find("function formatTime")]
    assert "paintStemMeters(" in apply
    callback = text[text.find("engine.setTimeCallback") : text.find("engine.setTimeCallback") + 1200]
    assert "paintStemMeters(" in callback
    css = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "style.css"
    ).read_text(encoding="utf-8")
    rule = css[css.find(".stem-meter {") : css.find(".stem-meter {") + 500]
    assert "width: 4.5rem" in rule
    assert "height: 0.4rem" in rule
    assert "transition: width 80ms linear" in rule


def test_sidebar_chord_posts_from_the_playhead():
    text = _mixer_main_ts()
    callback = text[text.find("engine.setTimeCallback") : text.find("engine.setTimeCallback") + 1600]
    assert "postSidebarChord(" in callback
    block = text[text.find("function sidebarChordPayload") : text.find("function seekPractice")]
    assert "chordAt(" in block
    assert "formatChordSymbol(" in block
    assert "chordDiagramSvg(" in block
    assert "capoDiagramSymbol(" in block
    assert 'source: "att-sidebar-chord"' in block
    assert "chords[0]" in block
    assert 'targetOrigin: "*"' in block or 'postMessage(message, "*")' in block
    assert "reportState(" not in block
    assert "setComponentValue(" not in block


def test_speed_key_lives_in_a_popover():
    text = _mixer_main_ts()
    assert 'id="practice-speed-popover"' in text
    assert 'aria-controls="practice-speed-popover"' in text
    popover = text[text.find('id="practice-speed-popover"') : text.find('id="count-in-status"')]
    assert 'id="practice-speed"' in popover
    assert 'id="practice-key"' in popover
    toolbar = text[
        text.find('<div class="mixer-transport">') : text.find('<div class="count-in-status"')
    ]
    assert 'id="btn-speed-key"' in toolbar
    assert 'id="practice-speed"' not in toolbar.split('id="practice-speed-popover"')[0]


def test_practice_empty_copy_names_the_reason():
    text = _mixer_main_ts()
    assert "Re-run separation to analyse this song." not in text
    assert "Re-run separation with analysis enabled." not in text
    assert "No chords found — re-run analysis." not in text
    assert "No sections found — re-run analysis." not in text
    assert "No lyrics found (instrumental, or the lyrics model is unavailable)." in text
    assert 'id="btn-practice-sheet"' in text


def test_master_sits_with_the_stage():
    text = _mixer_main_ts()
    stage = text[text.find('<div class="mixer-stage">') : text.find('<details class="mixer-practice-panel"')]
    assert 'id="master-vol"' in stage
    assert 'id="mix-menu"' in text
    assert "data-preset=\"karaoke\"" in text


def test_player_v2_puts_practice_after_stage():
    text = _mixer_main_ts()
    stage = text.find('<div class="mixer-stage">')
    panel = text.find('<details class="mixer-practice-panel"')
    assert stage != -1 and panel != -1
    assert stage < panel
    assert 'data-ui="v2"' in text


def test_load_stems_creates_context_without_resume():
    text = _mixer_main_ts()
    load = text[text.find("async loadStems(") : text.find("applyGains(gains")]
    assert "createContextForDecode" in load
    assert "ensureContext()" not in load
    assert ".resume()" not in load
    assert "createContextForDecode(): AudioContext" in text


def test_mixer_keeps_playing_when_the_context_suspends():
    text = _mixer_main_ts()
    bind = text[text.find("private bindContextState") : text.find("private rebuildGraphKeepingBuffers")]
    assert "softPauseFromInterrupt" not in bind
    assert "continueAfterInterrupt" in bind
    play = text[text.find("async play()") : text.find("async pause()")]
    assert "this.keepPlaying = true" in play
    assert "startStreamOutput" in play
    pause = text[text.find("async pause()") : text.find("async seek(")]
    assert "this.keepPlaying = false" in pause
    assert "stopStreamOutput" in pause
    hooks = text[text.find("installWakeHooks(): void") : text.find("getDuration()")]
    assert 'addEventListener("focus"' in hooks
    wake = text[text.find("async handleWake()") : text.find("private async continueAfterInterrupt")]
    assert "softPauseFromInterrupt" not in wake
    assert "this.keepPlaying" in wake
    soft = text[
        text.find("engine.setSoftPauseCallback") : text.find("function mediaSessionArtwork")
    ]
    assert "wantPlaying = false" not in soft
    assert "SLEEP_RESUME_HINT" not in soft
    assert "function publishMediaSession" in text
    assert "navigator.mediaSession" in text
    assert 'artist: "Audio Tools"' in text
    assert "hqdefault.jpg" in text
    assert "setActionHandler(\"play\"" in text or 'setActionHandler("play"' in text
    assert "setPositionState" in text
    assert "createMediaStreamDestination" in text
    assert "claimAudioSessionPlayback" in text
    assert 'audioSession.type = "playback"' in text
    ensure = text[text.find("async ensureContext()") : text.find("private ensureMasterBus")]
    assert "if (!this.keepPlaying)" in ensure
    bus = text[text.find("private ensureMasterBus") : text.find("private ensureOutputElement")]
    assert "createMediaStreamDestination" in bus
    assert "this.ctx.destination" not in bus or bus.find("createMediaStreamDestination") < bus.find(
        "this.ctx.destination"
    )


def test_restore_transport_does_not_auto_play():
    text = _mixer_main_ts()
    restore = text[text.find("function restoreTransport") : text.find("function statePayload")]
    assert "applyTransport" not in restore
    assert "wantPlaying" not in restore
    assert "engine.seek" in restore


def _waveform_bar_layout(n: int, width: float) -> tuple[float, float]:
    """Mirror of waveformBarLayout in the mixer frontend."""
    slot = width / max(1, n)
    bar_w = slot * 0.7
    return slot, bar_w


def test_waveform_bars_fit_viewbox_for_512_peaks():
    """512 bars + a 1px gap overflowed viewBox 400 and clipped ~half the wave."""
    text = _mixer_main_ts()
    layout = text[
        text.find("function waveformBarLayout") : text.find("function waveformSeekHtml")
    ]
    draw = text[
        text.find("function waveformSeekHtml") : text.find("function isTypingTarget")
    ]
    assert "width / Math.max(1, n)" in layout
    assert "slot * 0.7" in layout
    assert "const gap = 1" not in draw
    assert "Math.max(0.5," not in draw
    assert "i * slot" in draw

    width = 400.0
    n = 512
    slot, bar_w = _waveform_bar_layout(n, width)
    last_x = (n - 1) * slot + (slot - bar_w) / 2
    assert last_x + bar_w <= width + 1e-9
    first_x = (slot - bar_w) / 2
    assert first_x >= 0
    # Peak index i starts at i/n of the row — same mapping as playhead %.
    assert abs((256 * slot) / width - 0.5) < 1e-9


def test_mixer_live_metronome_hot_swap_without_full_reload():
    text = _mixer_main_ts()
    assert "replaceStemBuffer" in text
    assert "metronomeOptions" in text
    assert "buildMetronomeAudioBuffer" in text
    assert 's.id === "metronome" && metro && metro.times1x.length > 0' in text
    clicks = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "metronomeClicks.ts"
    ).read_text(encoding="utf-8")
    assert "export function applyClickRate" in clicks
    assert "export function buildMetronomeAudioBuffer" in clicks
    assert "hi_tick" in clicks
    assert "data-follow=\"smart\"" in text
    assert "data-follow=\"steady\"" in text
    assert "Follows the song's tempo changes" in text
    assert "Even clicks at one tempo" in text
    assert "steadyTimes1x" in clicks
    assert 'follow === "steady"' in clicks


def test_mixer_playback_presets_and_youtube_frame_are_wired():
    text = _mixer_main_ts()
    assert 'data-preset="all"' in text
    assert 'data-preset="karaoke"' in text
    assert 'data-preset="acapella"' in text
    assert 'data-preset="drumsBass"' in text
    assert "Drums + Bass" in text
    assert 'class="preset-chip"' in text
    assert "presetSoloMap" in text
    assert 'id !== "vocals" && id !== "metronome"' in text
    assert "function videoNeedsSeek" in text
    assert "youtubeVideoId" in text
    assert "Hide video" in text
    assert "Show video" in text
    assert "Open on YouTube" in text
    assert "controls: 0" in text
    assert "fs: 1" in text
    assert "localVideoUrl" in text
    assert "mixer-video-wrap" in text
    assert "wrap.hidden = !hasVideo || hideYoutubeVideo" in text
    helper = text[text.find("const VIDEO_DRIFT_SEC") : text.find("function presetSoloMap")]
    assert "0.4" in helper
    assert "2000" in helper
    assert "function videoNeedsSeek" in helper

    def video_needs_seek(audio: float, video: float, now_ms: float, last_ms: float) -> bool:
        if now_ms - last_ms < 2000:
            return False
        return abs(video - audio) > 0.4

    assert video_needs_seek(10.0, 10.2, 5000, 0) is False
    assert video_needs_seek(10.0, 10.5, 5000, 0) is True
    assert video_needs_seek(10.0, 12.0, 1000, 0) is False


def test_stem_mixer_accepts_optional_youtube_id():
    from ui.stem_mixer_component import stem_mixer

    params = inspect.signature(stem_mixer).parameters
    assert "youtube_video_id" in params
    assert params["youtube_video_id"].default is None
    assert "hide_youtube_video" in params
    assert params["hide_youtube_video"].default is False
    assert "local_video_url" in params
    assert params["local_video_url"].default is None
    assert "video_offset_sec" in params
    assert params["video_offset_sec"].default == 0.0


def test_mixer_remounts_picture_after_paint_and_offsets_seek():
    text = _mixer_main_ts()
    render = text[text.find("function renderUI") : text.find("function updateTrackTitleDisplay")]
    inner = render.find("root.innerHTML")
    assert inner > 0
    assert render.find("destroyYoutubePlayer()") < inner
    assert render.find("destroyLocalVideo()") < inner
    assert render.rfind("mountPicture();") > inner
    assert "function pictureTimeForMixer" in text
    assert "function mixerTimeForPicture" in text
    assert 'syncOrigin = "audio"' in text
    assert 'syncOrigin = "video"' in text


def test_mixer_picture_follows_practice_speed():
    """Practice Speed mirrors onto local/YouTube picture; Key does not."""
    text = _mixer_main_ts()
    assert "function applyPicturePlaybackRate" in text
    assert "function nearestYoutubePlaybackRate" in text
    assert "localVideoEl.playbackRate" in text
    assert "setPlaybackRate" in text
    assert "getAvailablePlaybackRates" in text
    assert "getEffectivePlaybackRate" in text
    write = text[
        text.find("function writePictureTo") : text.find("function nudgeYoutubeToAudio")
    ]
    assert "applyPicturePlaybackRate()" in write
    practice = text[
        text.find("function bindPracticeControls") : text.find("function allMuted")
    ]
    assert "afterSpeedChange" in practice
    assert "applyPicturePlaybackRate()" in practice
    # Key path must not call afterSpeedChange / picture rate.
    key_block = practice[practice.find("const applyKey") : practice.find("speed.oninput")]
    assert "afterSpeedChange" not in key_block
    assert "applyPicturePlaybackRate" not in key_block

    def picture_time(mixer: float, offset: float) -> float:
        offset = offset if offset > 0 else 0
        mixer = mixer if mixer > 0 else 0
        return mixer + offset

    def mixer_time(picture: float, offset: float, dur: float) -> float:
        offset = offset if offset > 0 else 0
        raw = picture - offset
        if not dur > 0:
            return max(0.0, raw)
        return max(0.0, min(dur, raw))

    assert picture_time(0, 12.5) == 12.5
    assert picture_time(3, 12.5) == 15.5
    assert mixer_time(15.5, 12.5, 30) == 3
    assert mixer_time(0, 12.5, 30) == 0
    assert mixer_time(100, 12.5, 30) == 30


def test_mixer_video_size_and_position_stay_inside_frame():
    text = _mixer_main_ts()
    assert "function clampVideoWidth" in text
    assert "function clampVideoBox" in text
    assert "function videoWidthGutter" in text
    assert "function bindLayoutResizeObserver" in text
    assert "function onMixerFrameResized" in text
    assert "ResizeObserver" in text
    assert 'id="btn-drag-video"' in text
    assert 'id="btn-resize-video"' in text
    assert "is-placed" in text
    assert "VIDEO_MIN_WIDTH = 160" in text
    assert "VIDEO_STEM_GUTTER = 160" in text
    assert "videoLayout" in text
    assert "bindLayoutResizeObserver()" in text
    assert "onMixerFrameResized" in text
    apply = text[text.find("function applyVideoLayout") : text.find("function trackVideoPointer")]
    assert "frameW > 0" in apply
    assert "onMixerFrameResized" in text

    def clamp_video_width(
        width: float, frame_width: float, snap: str = "left"
    ) -> float:
        gutter = 8.0 if snap in {"above", "below"} else 160.0
        max_w = max(1.0, frame_width - gutter)
        min_w = min(160.0, max_w)
        w = width if width == width else min_w  # NaN check
        return max(min_w, min(max_w, w))

    def clamp_video_box(
        x: float,
        y: float,
        width: float,
        frame_width: float,
        frame_height: float,
        box_height: float,
        snap: str = "left",
    ) -> tuple[float, float, float]:
        w = clamp_video_width(width, frame_width, snap)
        h = box_height if box_height > 0 else w * 9 / 16
        max_x = max(0.0, frame_width - w)
        max_y = max(0.0, frame_height - h)
        return (
            max(0.0, min(max_x, x)),
            max(0.0, min(max_y, y)),
            w,
        )

    assert clamp_video_width(80, 800) == 160
    assert clamp_video_width(900, 800) == 640
    assert clamp_video_width(320, 800) == 320
    assert clamp_video_width(900, 800, "above") == 792
    assert clamp_video_width(500, 300, "above") == 292
    x, y, w = clamp_video_box(700, 500, 200, 800, 400, 112.5)
    assert w == 200
    assert x == 600
    assert y == 287.5
    x2, y2, _w2 = clamp_video_box(-20, -10, 200, 800, 400, 112.5)
    assert x2 == 0
    assert y2 == 0


def test_mixer_video_dock_and_snaps():
    text = _mixer_main_ts()
    assert 'id="btn-dock-video"' in text
    assert 'data-snap="left"' in text
    assert 'data-snap="right"' in text
    assert 'data-snap="above"' in text
    assert 'data-snap="below"' in text
    assert ">Top</button>" in text
    assert ">Bottom</button>" in text
    assert ">Above</button>" not in text
    assert ">Below</button>" not in text
    assert 'snap: "right"' in text
    assert "function dockedVideoLayout" in text
    assert "function videoSnap" in text
    mount_yt = text[text.find("function mountYoutubePlayer") : text.find("function updateYoutubeChrome")]
    assert "width: 1920" in mount_yt
    assert "height: 1080" in mount_yt
    assert 'vq: "hd1080"' in mount_yt
    dock = text[text.find("function dockedVideoLayout") : text.find("let videoLayout")]
    assert "placed: false" in dock
    snap = text[text.find("function videoSnap") : text.find("function dockedVideoLayout")]
    assert 'return "right"' in snap
    assert 'value === "left"' in snap
    handler = text[text.find('id="btn-dock-video"') :]
    assert "dockedVideoLayout(videoLayout)" in handler
    assert "videoLayout.placed = false" in handler
    layout = text[text.find("function applyVideoLayout") : text.find("function trackVideoPointer")]
    assert "function syncStackedStemWidth" in text
    assert "syncStackedStemWidth(" in layout
    docked_at = layout.find("if (!videoLayout.placed)")
    docked = layout[docked_at : layout.find("return;", docked_at)]
    assert "scheduleFrameHeight()" in docked
    assert "syncStackedStemWidth(snap, false)" in docked
    render = text[text.find("function renderUI") : text.find("function updateTrackTitleDisplay")]
    assert render.rfind("applyVideoLayout()") < render.rfind("scheduleFrameHeight()")
    assert render.rfind("mountPicture()") < render.rfind("scheduleFrameHeight()")
    toolbar = render[render.find("mixer-video-toolbar") : render.find('id="yt-player-slot"')]
    assert 'aria-label="Place video"' in toolbar
    assert 'aria-label="Video position"' in toolbar
    assert "video-toolbar-divider" in toolbar
    top_at = toolbar.find('data-snap="above"')
    bottom_at = toolbar.find('data-snap="below"')
    left_at = toolbar.find('data-snap="left"')
    right_at = toolbar.find('data-snap="right"')
    assert 0 <= top_at < bottom_at < left_at < right_at
    hide_at = toolbar.find("btn-hide-video")
    assert 0 <= hide_at < top_at
    assert 'class="preset-chip"' in render
    assert 'class="video-toolbar-btn' in render

    def docked_video_layout(layout: dict) -> dict:
        snap_name = (
            layout["snap"] if layout["snap"] in {"left", "above", "below"} else "right"
        )
        return {
            "placed": False,
            "snap": snap_name,
            "width": layout["width"],
            "x": layout["x"],
            "y": layout["y"],
        }

    docked = docked_video_layout(
        {"placed": True, "snap": "right", "width": 240, "x": 12, "y": 8}
    )
    assert docked["placed"] is False
    assert docked["snap"] == "right"
    assert docked["width"] == 240
    unknown = docked_video_layout(
        {"placed": True, "snap": "floating", "width": 180, "x": 1, "y": 2}
    )
    assert unknown["snap"] == "right"
    assert unknown["width"] == 180

    def sync_stacked_stem_width(
        snap_name: str, placed: bool, width: float
    ) -> tuple[bool, bool]:
        stacked = (not placed) and snap_name in {"above", "below"}
        sized = stacked and width > 0
        return stacked, sized

    assert sync_stacked_stem_width("above", False, 320) == (True, True)
    assert sync_stacked_stem_width("above", False, 0) == (True, False)
    assert sync_stacked_stem_width("left", False, 320) == (False, False)
    assert sync_stacked_stem_width("above", True, 320) == (False, False)

    css = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "style.css"
    ).read_text(encoding="utf-8")
    presets = css[css.find(".mixer-presets {") : css.find(".mixer-stage {")]
    assert "preset-chip" in presets
    assert "var(--secondary)" in presets
    assert ".video-toolbar-btn" in css
    assert ".video-snap-btn" in css
    assert "video-toolbar-divider" in css
    assert "is-video-sized" in css
    assert "align-items: stretch" in css[
        css.find('.mixer-stage[data-snap="above"]') : css.find(
            '.mixer-stage[data-snap="below"] .mixer-video-wrap'
        )
    ]

def test_mixer_picture_play_starts_stems_after_metadata():
    text = _mixer_main_ts()
    play = text[
        text.find('video.addEventListener("play"') : text.find('video.addEventListener("pause"')
    ]
    assert "video.pause()" not in play
    assert "localPlayFromUs" in play
    assert "startStemsFromPicture()" in play

    start = text[
        text.find("function startStemsFromPicture") : text.find("function playLocalVideo")
    ]
    assert "wantPlaying = true" in start
    assert 'transportPending = "play"' in start
    assert "applyTransport()" in start

    write = text[text.find("function writePictureTo") : text.find("function nudgeYoutubeToAudio")]
    assert "HAVE_METADATA" in write
    assert "readyState < HAVE_METADATA" in write
    assert "loadedmetadata" in write
    assert write.find("readyState < HAVE_METADATA") < write.find("video.currentTime = pictureT")

    local_play = text[text.find("function playLocalVideo") : text.find("function playYoutubeVideo")]
    assert ".catch(" in local_play
    assert "video.pause()" not in local_play

    yt = text[text.find("onStateChange:") : text.find("onError:")]
    assert "pauseVideo()" not in yt
    assert "youtubePlayFromUsUntil" in yt
    assert "startStemsFromPicture()" in yt

    def picture_action(ready_state: int, playing: bool) -> str:
        if ready_state < 1:
            return "wait"
        return "play" if playing else "pause"

    assert picture_action(0, True) == "wait"
    assert picture_action(1, True) == "play"
    assert picture_action(1, False) == "pause"


def test_mixer_local_preview_error_mounts_youtube():
    text = _mixer_main_ts()
    apply = text[text.find("function applyYoutubeArgs") : text.find("const SLEEP_RESUME_HINT")]
    assert 'nextId ? ""' not in apply
    assert "localVideoFailedUrl" in apply
    mount = text[text.find("function mountPicture") : text.find("function applyYoutubeArgs")]
    assert mount.find("mountLocalVideo()") < mount.find("mountYoutubePlayer()")
    local = text[text.find("function mountLocalVideo") : text.find("function mountYoutubePlayer")]
    guard_at = local.find("if (!slot")
    guard = local[guard_at : local.find("{", guard_at)]
    assert "youtubeVideoId" not in guard
    assert 'video.addEventListener("error"' in local
    abandon = text[
        text.find("function abandonUnplayableLocalVideo") : text.find("function mountLocalVideo")
    ]
    assert "localVideoFailedUrl = localVideoUrl" in abandon
    assert "mountYoutubePlayer()" in abandon
    assert "!youtubeVideoId" in abandon


def test_mixer_floating_video_is_an_opaque_panel():
    css = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "style.css"
    ).read_text(encoding="utf-8")
    placed = css[css.find(".mixer-video-wrap.is-placed {") : css.find(".mixer-video-toolbar {")]
    assert "background: var(--bg)" in placed
    assert "padding:" in placed
    assert "border:" in placed or "box-shadow:" in placed
    assert "z-index: 20" in placed
    assert "overflow: hidden" not in placed
    toolbar = css[
        css.find(".mixer-video-wrap.is-placed .mixer-video-toolbar") : css.find(
            ".mixer-video-wrap.is-placed .mixer-video-resize"
        )
    ]
    assert "z-index: 2" in toolbar
    assert "background: var(--bg)" in toolbar
    picture_at = css.find(".mixer-video-wrap.is-placed .mixer-video {")
    picture = css[picture_at : css.find(".mixer-video-toolbar {", picture_at)]
    assert "overflow: hidden" in picture


def test_mixer_stem_wave_height_when_video_present():
    text = _mixer_main_ts()
    assert "STEM_WAVE_DEFAULT = 52" in text
    assert "STEM_WAVE_MIN = 32" in text
    assert "STEM_WAVE_MAX = 120" in text
    assert "function clampStemWaveHeight" in text
    assert "function applyStemWaveHeight" in text
    assert 'id="btn-resize-stems"' in text
    assert "function bindStemWaveGestures" in text
    assert "pictureIsVisible()" in text
    chrome = text[text.find("function updateYoutubeChrome") : text.find("function mountPicture")]
    assert "applyStemWaveHeight()" in chrome
    apply = text[text.find("function applyStemWaveHeight") : text.find("function presetSoloMap")]
    assert "--stem-wave-height" in apply
    assert "handle.hidden = !pictureIsVisible()" in apply

    def clamp_stem_wave_height(height: float) -> float:
        return max(32.0, min(120.0, height if height == height else 52.0))

    assert clamp_stem_wave_height(20) == 32
    assert clamp_stem_wave_height(200) == 120
    assert clamp_stem_wave_height(64) == 64

    css = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "style.css"
    ).read_text(encoding="utf-8")
    wave = css[css.find(".waveform-svg {") : css.find(".waveform-svg .wave-baseline")]
    assert "var(--stem-wave-height" in wave
    assert "mixer-stems-resize" in css
    assert "ns-resize" in css


def test_paused_picture_seek_moves_stems_and_ignores_our_echo():
    text = _mixer_main_ts()
    assert "function pictureSeekDecision" in text
    assert "function seekStemsFromPicture" in text
    assert "function applyPictureSeek" in text

    seeked = text[
        text.find('video.addEventListener("seeked"') : text.find("nudgeYoutubeToAudio();")
    ]
    assert "applyPictureSeek(" in seeked
    assert "VIDEO_RESYNC_COOLDOWN_MS" not in seeked
    assert "video.controls = false" in text
    assert "video.muted = true" in text

    sync = text[
        text.find("function syncPictureToStems") : text.find("function abandonUnplayableLocalVideo")
    ]
    assert "applyPictureSeek(" in sync
    assert "startPicturePoll" in text

    apply = text[text.find("function applyPictureSeek") : text.find("function syncPictureToStems")]
    assert "pictureSeekDecision(" in apply
    defer = apply[apply.find('decision === "defer"') : apply.find('decision === "seek-stems"')]
    assert "lastPictureObserved" not in defer
    assert "deferredPictureSec = picture" in defer

    stems = text[text.find("function seekStemsFromPicture") : text.find("function applyPictureSeek")]
    assert "engine.seek(" in stems
    assert "writePictureTo" not in stems
    assert ".play(" not in stems
    assert "startStemsFromPicture" not in stems

    drift = 0.4
    cooldown_ms = 2000
    stable_sec = 0.05

    def picture_time(mixer: float, offset: float) -> float:
        offset = offset if offset > 0 else 0.0
        mixer = mixer if mixer > 0 else 0.0
        return mixer + offset

    def video_needs_seek(audio: float, video: float, now_ms: float, last_ms: float) -> bool:
        if now_ms - last_ms < cooldown_ms:
            return False
        return abs(video - audio) > drift

    def picture_seek_decision(inp: dict) -> str:
        echo_window = inp["now_ms"] - inp["video_sync_at_ms"] < cooldown_ms
        commanded = inp["commanded_picture_sec"]
        near_command = commanded is not None and abs(inp["picture_sec"] - commanded) <= drift
        if inp["sync_origin"] == "audio" or inp["now_ms"] < inp["suppress_until_ms"]:
            return "echo"
        if echo_window and near_command:
            return "echo"
        user_jump = inp["from_seeked_event"]
        if not user_jump and inp["last_picture_sec"] >= 0 and inp["last_mixer_sec"] >= 0:
            picture_moved = inp["picture_sec"] - inp["last_picture_sec"]
            mixer_moved = inp["mixer_sec"] - inp["last_mixer_sec"]
            user_jump = abs(picture_moved - mixer_moved) > drift
        if user_jump:
            if inp["from_seeked_event"]:
                return "seek-stems"
            if echo_window and not near_command:
                expected = picture_time(inp["mixer_sec"], inp["offset_sec"])
                away_from_mixer = abs(inp["picture_sec"] - expected) > drift
                away_from_command = commanded is None or abs(inp["picture_sec"] - commanded) > drift
                deferred = inp["deferred_picture_sec"]
                stable = deferred is not None and abs(inp["picture_sec"] - deferred) <= stable_sec
                if stable and away_from_mixer and away_from_command:
                    return "seek-stems"
                return "defer"
            return "seek-stems"
        if (
            inp["playing"]
            and inp["sync_origin"] != "video"
            and video_needs_seek(
                picture_time(inp["mixer_sec"], inp["offset_sec"]),
                inp["picture_sec"],
                inp["now_ms"],
                inp["video_sync_at_ms"],
            )
        ):
            return "pull-picture"
        return "hold"

    base = {
        "playing": False,
        "sync_origin": None,
        "now_ms": 10_000.0,
        "suppress_until_ms": 0.0,
        "video_sync_at_ms": 0.0,
        "picture_sec": 25.0,
        "mixer_sec": 0.0,
        "offset_sec": 0.0,
        "last_picture_sec": 10.0,
        "last_mixer_sec": 0.0,
        "commanded_picture_sec": None,
        "deferred_picture_sec": None,
        "from_seeked_event": False,
    }
    assert picture_seek_decision(base) == "seek-stems"
    small = dict(base, picture_sec=10.2, mixer_sec=10.0, last_picture_sec=10.0, last_mixer_sec=10.0)
    assert picture_seek_decision(small) == "hold"
    echo = dict(base, sync_origin="audio")
    assert picture_seek_decision(echo) == "echo"
    both = dict(base, picture_sec=15.0, mixer_sec=5.0, last_picture_sec=10.0, last_mixer_sec=0.0)
    assert picture_seek_decision(both) == "hold"
    first = dict(
        base,
        now_ms=500.0,
        video_sync_at_ms=0.0,
        commanded_picture_sec=10.0,
        deferred_picture_sec=None,
    )
    assert picture_seek_decision(first) == "defer"
    stable = dict(first, deferred_picture_sec=25.0)
    assert picture_seek_decision(stable) == "seek-stems"
    drifting = dict(
        base,
        playing=True,
        picture_sec=12.0,
        mixer_sec=0.0,
        last_picture_sec=12.0,
        last_mixer_sec=0.0,
        now_ms=1_000.0,
        video_sync_at_ms=0.0,
    )
    assert picture_seek_decision(drifting) == "hold"
    assert picture_seek_decision(dict(drifting, now_ms=2_500.0)) == "pull-picture"
    section = dict(base, offset_sec=12.5, picture_sec=27.5, last_picture_sec=12.5)
    assert picture_seek_decision(section) == "seek-stems"


def test_mixer_seek_and_master_are_filled_bars():
    """Bottom player seek + Master + Speed/Key use filled bars."""
    css = (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / "style.css"
    ).read_text(encoding="utf-8")
    mini = _mixer_src("miniPlayer.ts")
    assert "--played" in mini
    assert "linear-gradient" in mini
    assert "::-webkit-slider-runnable-track" in mini
    assert "::-webkit-slider-thumb" in mini

    master = css[
        css.find(".mixer .slider-master {") : css.find("/* Practice = grouped panel")
    ]
    assert "--range-fill" in master
    assert 'input[type="range"].slider-master::-webkit-slider-thumb' in master
    assert 'input[type="range"].slider-master::-webkit-slider-runnable-track' in master
    assert "linear-gradient" in master
    assert "height: 12px" in master
    assert "width: 22px" in master
    assert "border-radius: 999px" in master
    assert "-webkit-appearance: none" in master
    assert "border-radius: 50%" not in master

    text = _mixer_main_ts()
    assert "function syncRangeFill" in text
    assert 'el.style.setProperty("--range-fill"' in text
    assert "syncRangeFill(masterVol)" in text
    assert "syncRangeFill(speed)" in text
    assert "syncRangeFill(key)" in text
    assert "Speed &amp; Key" in text or "Speed & Key" in text
    assert ">Reset<" in text or '">Reset</button>' in text
    assert "Save current mix keeps Speed and Key" in text
    assert "playbackRate" in text
    assert "playbackSemitones" in text
    assert "reportState(true)" in text[
        text.find("const persist = ()") : text.find("const afterSpeedChange")
    ]

    speed_key = css[
        css.find("/* Speed & Key = same filled bar") : css.find(".practice-export-note")
    ]
    assert 'input[type="range"].slider-speed::-webkit-slider-runnable-track' in speed_key
    assert 'input[type="range"].slider-key::-webkit-slider-runnable-track' in speed_key
    assert "--range-fill" in speed_key
    assert "linear-gradient" in speed_key
    assert "border-radius: 999px" in speed_key
    assert "border-radius: 3px" not in speed_key
    assert "practice-export-note" in css



def _mixer_src(name: str) -> str:
    return (
        Path(__file__).resolve().parents[1]
        / "ui"
        / "stem_mixer_component"
        / "frontend"
        / "src"
        / name
    ).read_text(encoding="utf-8")


def test_pan_law_is_written_down_once_in_pan_ts():
    pan = _mixer_src("pan.ts")
    # The law is stated in words and math in the module header, nowhere else.
    assert "Law: the Web Audio `StereoPannerNode` (equal-power)" in pan
    assert "cos(x * pi/2)" in pan and "sin(x * pi/2)" in pan
    assert "center passes the stem through unchanged" in pan
    for name in ("PAN_MIN = -100", "PAN_MAX = 100", "PAN_DEFAULT = 0", "PAN_DETENT = 4"):
        assert name in pan
    for fn in ("clampPan", "panToUnit", "formatPan", "panSpoken", "snapPanToCenter", "panMatrix"):
        assert f"export function {fn}" in pan
    main = _mixer_main_ts()
    assert "cos(" not in main and "Math.PI" not in main.split("class StemMixerEngine")[0]


def test_mixer_stem_bus_pans_after_gain_and_survives_rebuild():
    main = _mixer_main_ts()
    # One helper builds every stem bus: gain -> panner -> master.
    assert main.count("this.addStemBus(") == 4
    assert "gain.connect(panner)" in main and "panner.connect(this.masterGain!)" in main
    assert "createStemPanner(ctx)" in main
    # Pan is kept across an AudioContext rebuild and a stem buffer hot-swap.
    assert "this.applyPans(this.lastPans)" in main
    assert "private panners = new Map<string, StereoPannerNode>()" in main
    # Gains still come from effectiveGains; pan never changes mute/solo/level.
    assert "gains[id] = audible ? dbToLinear(db) * masterLin : 0;" in main
    assert "engine.applyPans(state.pan)" in main


def test_mixer_pan_slider_is_live_reported_on_release_and_centers():
    main = _mixer_main_ts()
    assert 'class="pan-slider"' in main
    assert 'min="${PAN_MIN}" max="${PAN_MAX}" step="1"' in main
    assert 'aria-valuetext="${panSpoken(pan)}"' in main
    assert '<span class="pan-val" aria-hidden="true">${formatPan(pan)}</span>' in main
    handler = main[main.find('querySelectorAll<HTMLInputElement>(".pan-slider").forEach((el) => {\n    const id') :]
    handler = handler[: handler.find('querySelectorAll<HTMLButtonElement>("button.toggle.mute")')]
    # Live while dragging, then one report on release (same as the volume faders).
    assert "engine.applyPans(state.pan)" in handler
    assert "el.onchange = () => {\n      reportState(true);" in handler
    # Detent applies to drags only, never to arrow keys; double-click centers.
    assert "dragging ? snapPanToCenter(raw) : raw" in handler
    assert 'addEventListener("keydown", endDrag)' in handler
    assert "el.ondblclick" in handler and "PAN_DEFAULT" in handler
    # Pan state is reported and restored.
    assert "pan: { ...state.pan }," in main
    assert "initialPan?: Record<string, number>;" in main
    assert "clampPan((args.initialPan ?? {})[s.id])" in main
    # Reset puts every stem back to center.
    assert "state.pan[stem.id] = PAN_DEFAULT;" in main


def test_mixer_pan_reaches_the_saved_mix():
    main = _mixer_main_ts()
    # Phase 1: saved mixes match playback, so the old listening-only note is gone.
    assert "saved files keep every track centered" not in main
    page = (Path(__file__).resolve().parents[1] / "ui" / "pages" / "isolate.py").read_text(
        encoding="utf-8"
    )
    build = page[page.find("def _build_current_mix") : page.find("def _metronome_payload_for_mixer")]
    assert "pans=pans" in build
    assert "pans={n: clamp_pan((pans or {}).get(n)) for n in stem_names}" in build
    assert "pans=pans" in page[page.find("def _render_downloads_panel") :]


def test_mixer_count_in_holds_the_transport_at_the_loop_start():
    main = _mixer_main_ts()
    assert "if (this.ctx.currentTime < this.startedAt) return this.offset;" in main
    assert "Math.ceil(remaining / (60 / bpm) - 0.05)" in main


def test_mixer_says_found_chords_can_be_wrong():
    main = _mixer_main_ts()
    # Plain words: "Demo", "roots" and "dense mixes" read as a developer note.
    assert (
        "Chords are found automatically and can be wrong, most often in busy songs. Check by ear."
        in main
    )
    assert "roots can drift" not in main
    assert "Draft chords — a starting point; verify by ear." not in main
    css = _mixer_src("style.css")
    assert ".practice-note {" in css


def test_mixer_practice_restore_cannot_undo_a_local_loop_or_count_in_edit():
    main = _mixer_main_ts()
    # Once per song. Comparing with the last value was not enough: a rerun carries the
    # value from before the edit, which looked new, so a loop could not be turned off.
    assert "if (!loopRestored && engine.getDuration() > 0) {" in main
    assert "if (!countInRestored) {" in main
    # A new run resets the markers so its restored state is applied.
    assert "loopRestored = false;\n  countInRestored = false;" in main


def test_single_persistent_bottom_player_and_no_iframe_title_tooltip():
    """One player only: the pinned bottom bar is always shown, top transport has no
    duplicate play/seek controls, video has no native controls bar, and the host
    iframe's Streamlit module-name title tooltip is stripped.
    """
    main = _mixer_main_ts()
    mini = _mixer_src("miniPlayer.ts")
    toolbar = main[
        main.find('<div class="mixer-transport">') : main.find('<div class="count-in-status"')
    ]
    assert 'id="btn-playpause"' not in toolbar
    assert 'id="seek"' not in toolbar
    assert "mixer-transport-controls" not in main
    assert "video.controls = false" in main
    assert "controls: 0" in main
    assert 'removeAttribute("title")' in mini or 'removeAttribute("title")' in main
    assert 'aria-label="Restart"' in mini
    assert 'aria-label="Back 5 seconds"' in mini
    assert 'aria-label="Forward 5 seconds"' in mini
    assert "--color-accent-primary, #F6AD49" in mini
    assert "miniPlayer?.show()" in main


def test_mixer_pan_layout_reads_in_words_and_stacks_when_narrow():
    css = _mixer_src("style.css")
    assert '"name vol mute solo pan"' in css
    assert ".stem-pan {" in css and ".pan-val {" in css
    # Readouts are at least 13px (0.82rem at a 16px root) and not dimmed.
    pan_val = css[css.find(".pan-val {") :]
    assert "font-size: 0.82rem" in pan_val[: pan_val.find("}")]
    assert "opacity" not in pan_val[: pan_val.find("}")]
    narrow = css[css.find("@media (max-width: 520px)") :]
    assert '"pan pan pan"' in narrow
    assert "grid-row: 2;" in narrow  # value sits under the slider


def test_stem_mixer_accepts_initial_pan_and_isolate_passes_it_clamped():
    from ui.stem_mixer_component import stem_mixer

    params = inspect.signature(stem_mixer).parameters
    assert "initial_pan" in params and params["initial_pan"].default is None
    page = (Path(__file__).resolve().parents[1] / "ui" / "pages" / "isolate.py").read_text(
        encoding="utf-8"
    )
    assert 'saved_pan = (\n        seed_mixer_state.get("pan")' in page
    assert "initial_pan={n: clamp_pan(saved_pan.get(n)) for n in stem_names}," in page


def test_clamp_pan_matches_the_browser_clamp():
    from ui.isolate_state import clamp_pan

    assert clamp_pan(0) == 0 and clamp_pan(37) == 37 and clamp_pan(-37) == -37
    assert clamp_pan(250) == 100 and clamp_pan(-250) == -100
    assert clamp_pan(12.6) == 13 and clamp_pan("42") == 42
    for junk in (None, "", "left", float("nan"), float("inf"), float("-inf"), [], {}):
        assert clamp_pan(junk) == 0


def test_stem_group_fields_fold_break_down_children_only():
    from audio_to_tab.mixer import _COMPOSITE_SEPARATOR
    from ui.isolate_state import stem_group_fields

    assert _COMPOSITE_SEPARATOR == "::"  # stem_group_fields hard-codes the same separator
    assert stem_group_fields("other::guitar") == {
        "group": "other",
        "groupLabel": "Other",
        "shortLabel": "Guitar",
    }
    # A custom stem id still gets a readable label.
    assert stem_group_fields("drums::hi_hat") == {
        "group": "drums",
        "groupLabel": "Drums",
        "shortLabel": "Hi Hat",
    }
    for plain in ("vocals", "metronome", "lead_guitar", "", "::", "other::", "::guitar"):
        assert stem_group_fields(plain) == {}
    page = (Path(__file__).resolve().parents[1] / "ui" / "pages" / "isolate.py").read_text(
        encoding="utf-8"
    )
    assert "**stem_group_fields(name)," in page


def test_mixer_group_row_is_a_disclosure_with_no_fader_and_no_sum():
    main = _mixer_main_ts()
    start = main.find("function stemListItems")
    end = main.find("function updateStemChrome")
    block = main[start:end]
    # Two or more children of one parent fold together; a lone child stays a plain row.
    assert "members.length < 2" in block
    assert "emitted.has(stem.group)" in block
    # A real, labelled disclosure button: expanded state, controlled region, native button.
    assert '<button type="button" class="group-toggle" aria-expanded="${open}"' in block
    assert 'aria-controls="${bodyId}"' in block
    assert "body.hidden = !open;" in block
    assert 'btn.setAttribute("aria-expanded", open ? "true" : "false");' in block
    # Hiding is view state only: nothing in the group code touches gains, mute, or solo.
    # No fader, no writes to mixer state: the summary only reads mute and solo.
    for forbidden in ("applyGains", "reportState", "state.volumesDb", "range", "= !state."):
        assert forbidden not in block, forbidden
    assert "state.muted[id] =" not in block and "state.soloed[id] =" not in block
    # Hidden rows still say what they are doing, in words.
    assert "`${ids.length} stems`" in block
    assert "`${muted} muted`" in block and "`${soloed} solo`" in block
    # Space on the header folds it instead of toggling play.
    assert 'e.target.closest(".group-toggle")' in main
    # Each new mix opens with every group expanded.
    assert "collapsedGroups.clear();" in main
    # Names inside a group drop the "(from Parent)" tail; labels for assistive tech keep it.
    assert "inGroup ? stem.shortLabel || stem.label : stem.label" in main
    assert "aria-label=\"${muted ? \"Unmute\" : \"Mute\"} ${escapeHtml(stem.label)}\"" in main


def test_mixer_group_row_css_wins_over_button_defaults_and_points_down_when_open():
    css = _mixer_src("style.css")
    assert ".mixer button.group-toggle {" in css  # beats the generic `.mixer button` rule
    toggle = css[css.find(".mixer button.group-toggle {") :]
    toggle = toggle[: toggle.find("}")]
    assert "min-height: 40px" in toggle and "text-align: start" in toggle
    assert 'aria-expanded="true"] .group-caret' in css and "rotate(90deg)" in css
    assert ".stem-group-rows[hidden]" in css and "display: none" in css
    meta = css[css.find(".group-meta {") :]
    meta = meta[: meta.find("}")]
    assert "font-size: 0.82rem" in meta and "opacity" not in meta  # readable, not dimmed
    assert "prefers-reduced-motion" in css


def test_decoded_peaks_keep_server_peaks():
    """Server peaks already paint the rows; recomputing them blocks the main thread."""
    text = _mixer_main_ts()
    body = text[text.find("function applyDecodedPeaks(): void {") : text.find("function metronomeToolbarHtml")]
    assert "stem.peaks?.length" in body
    assert body.find("stem.peaks?.length") < body.find("peaksFromBuffer(buf)")


def _run_mixer_module(module: str, body: str) -> object:
    import json
    import subprocess

    src = Path(__file__).resolve().parents[1] / "ui" / "stem_mixer_component" / "frontend" / "src" / module
    script = r"""
const ts = require("typescript");
const fs = require("fs");
const out = ts.transpileModule(fs.readFileSync(process.argv[1], "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText;
const module = { exports: {} };
const api = new Function("exports", "module", out + "\nreturn module.exports;")(module.exports, module);
""" + body
    run = subprocess.run(
        ["node", "-e", script, str(src)], cwd=src.parents[1], capture_output=True, text=True, check=False
    )
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_wav_sample_rate_reads_the_fmt_chunk():
    """Decoding at the file's own rate skips a resample of every stem (48 kHz devices)."""
    result = _run_mixer_module(
        "audioRate.ts",
        r"""
function wav(rate, extraChunk) {
  const parts = [];
  const u32 = (n) => { const b = Buffer.alloc(4); b.writeUInt32LE(n); return b; };
  const u16 = (n) => { const b = Buffer.alloc(2); b.writeUInt16LE(n); return b; };
  const chunks = [];
  if (extraChunk) chunks.push(Buffer.concat([Buffer.from("LIST"), u32(3), Buffer.from("abc"), Buffer.alloc(1)]));
  chunks.push(Buffer.concat([Buffer.from("fmt "), u32(16), u16(1), u16(2), u32(rate), u32(rate * 4), u16(4), u16(16)]));
  chunks.push(Buffer.concat([Buffer.from("data"), u32(0)]));
  const body = Buffer.concat([Buffer.from("WAVE"), ...chunks]);
  const all = Buffer.concat([Buffer.from("RIFF"), u32(body.length), body]);
  return all.buffer.slice(all.byteOffset, all.byteOffset + all.length);
}
process.stdout.write(JSON.stringify({
  plain: api.wavSampleRate(wav(44100, false)),
  afterList: api.wavSampleRate(wav(48000, true)),
  notWav: api.wavSampleRate(new TextEncoder().encode("ID3 not a wav file....").buffer),
  tiny: api.wavSampleRate(new ArrayBuffer(4)),
  silly: api.wavSampleRate(wav(1000, false)),
}));
""",
    )
    assert result == {"plain": 44100, "afterList": 48000, "notWav": None, "tiny": None, "silly": None}


def test_mixer_decodes_at_the_stem_sample_rate():
    text = _mixer_main_ts()
    load = text[text.find("async loadStems(") : text.find("/** Hot-swap one stem buffer")]
    assert "wavSampleRate(arr)" in load
    assert load.find("wavSampleRate(arr)") < load.find("decodeAudioData")
    assert "new AudioContext()" not in text
    assert text.count("newAudioContext(this.decodeRate)") == 2



def test_stem_rate_is_used_on_chromium_only():
    """Measured: Chromium decode 2.1–2.6 s → 0.9–1.3 s at the stem rate; WebKit saves
    ~0.18 s but resamples for the whole playback (+~0.8 pt CPU), so it keeps the device rate."""
    result = _run_mixer_module(
        "audioRate.ts",
        r"""
process.stdout.write(JSON.stringify({
  webview2: api.preferStemRate("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"),
  chrome: api.preferStemRate("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
  wkwebview: api.preferStemRate("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)"),
  safari: api.preferStemRate("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"),
}));
""",
    )
    assert result == {"webview2": True, "chrome": True, "wkwebview": False, "safari": False}
    text = _mixer_main_ts()
    load = text[text.find("async loadStems(") : text.find("/** Hot-swap one stem buffer")]
    assert "preferStemRate(navigator.userAgent) ? wavSampleRate(arr) : null" in load


def test_fetch_ahead_overlaps_the_next_fetch_with_the_current_decode():
    """Switching mixes fetched and decoded six stems in series (~2.8 s); fetching the
    next stem during the current decode hides the fetch time without holding every file."""
    result = _run_mixer_module(
        "fetchAhead.ts",
        r"""
(async () => {
  const log = [];
  const load = (n) => { log.push(`start ${n}`); return new Promise((ok, bad) => setTimeout(() => n === 2 ? bad(new Error("boom")) : ok(n * 10), 5)); };
  const seen = [];
  for await (const { item, result } of api.fetchAhead([1, 2, 3, 4], load, 1)) {
    log.push(`use ${item}`);
    seen.push(result.ok ? result.value : String(result.error.message));
    await new Promise((r) => setTimeout(r, 20));
  }
  const empty = [];
  for await (const x of api.fetchAhead([], load, 1)) empty.push(x);
  process.stdout.write(JSON.stringify({ log, seen, empty }));
})();
""",
    )
    assert result["seen"] == [10, "boom", 30, 40]
    assert result["empty"] == []
    # Item n+1 starts before item n is used; never more than one ahead.
    assert result["log"] == [
        "start 1", "start 2", "use 1", "start 3", "use 2", "start 4", "use 3", "use 4",
    ]


def test_load_stems_fetches_ahead_without_copying_each_file():
    text = _mixer_main_ts()
    load = text[text.find("async loadStems(") : text.find("/** Hot-swap one stem buffer")]
    assert "fetchAhead(" in load
    assert "await fetch(stem.url)" in load
    # decodeAudioData may detach its input; nothing reads the bytes afterwards.
    assert "arr.slice(0)" not in load


def test_decode_cache_keeps_only_top_window_objects_within_its_budget():
    """A remounted mixer (mix switch, Home round trip) reuses decoded stems from the top
    window. Everything stored must come from the top window's realm, or the dead iframe
    it came from stays alive."""
    result = _run_mixer_module(
        "decodeCache.ts",
        r"""
(async () => {
  class HostMap extends Map {}
  const decoded = [];
  class HostOffline {
    constructor(ch, len, rate) { this.rate = rate; }
    async decodeAudioData(data) {
      decoded.push(this.rate);
      // 1 MiB per buffer: 131072 frames x 2 channels x 4 bytes.
      return { realm: "host", length: 131072, numberOfChannels: 2, sampleRate: this.rate, data };
    }
  }
  const host = { Map: HostMap, OfflineAudioContext: HostOffline };
  const out = {};
  out.disabled = [api.openDecodeCache(host, 0) === null, api.openDecodeCache(null, 2048) === null];
  const cache = api.openDecodeCache(host, 2.5);
  out.storeIsHostMap = host.__attDecodedStems instanceof HostMap;
  const a = await cache.decode("/a", new ArrayBuffer(8), 48000);
  out.realm = a.realm;
  out.rate = decoded[0];
  await cache.decode("/b", new ArrayBuffer(8), 48000);
  await cache.decode("/c", new ArrayBuffer(8), 48000);
  out.hitA = cache.get("/a") === a;           // touching /a makes /b the oldest
  out.miss = cache.get("/zzz") === undefined;
  await cache.decode("/d", new ArrayBuffer(8), 48000);
  cache.trim(["/c", "/d"]);                  // 4 MiB, budget 2.5 MiB, keep c+d
  out.afterTrim = [...host.__attDecodedStems.keys()];
  cache.trim(["/c", "/d"]);
  out.keepWins = [...host.__attDecodedStems.keys()];
  // A second mount finds the same store.
  out.shared = api.openDecodeCache(host, 2.5).get("/c") !== undefined;
  process.stdout.write(JSON.stringify(out));
})();
""",
    )
    assert result["disabled"] == [True, True]
    assert result["storeIsHostMap"] is True
    assert result["realm"] == "host"
    assert result["rate"] == 48000
    assert result["hitA"] is True and result["miss"] is True
    # Oldest first (/b), then /a; current stems stay even over budget.
    assert result["afterTrim"] == ["/c", "/d"]
    assert result["keepWins"] == ["/c", "/d"]
    assert result["shared"] is True


def test_load_stems_reuses_cached_decodes_before_fetching():
    text = _mixer_main_ts()
    load = text[text.find("async loadStems(") : text.find("/** Hot-swap one stem buffer")]
    hit = load.find("this.decodeCache?.get(stem.url)")
    assert hit != -1 and hit < load.find("fetchAhead(")
    assert "this.decodeCache.decode(stem.url, arr, ctx.sampleRate)" in load
    assert "this.decodeCache?.trim(stems.map((s) => s.url))" in load
    assert "openDecodeCache(topWindowHost(), Number(args.decodeCacheMb) || 0)" in text


def test_metronome_buffer_is_unchanged_and_built_without_extra_full_copies():
    """The click track was rebuilt with four song-length arrays on every mixer mount
    (~66 ms of a 130 ms stall). Output must stay sample-for-sample the same."""
    result = _run_mixer_module(
        "metronomeClicks.ts",
        r"""
const ctx = { sampleRate: 48000, createBuffer(ch, n, sr) {
  const chans = Array.from({ length: ch }, () => new Float32Array(n));
  return { chans, copyToChannel(src, c) { chans[c].set(src.subarray(0, n)); } };
} };
const times1x = []; for (let t = 0.25; t < 30; t += 0.5) times1x.push(+t.toFixed(3));
const cfg = { times1x, refSec: 0.25, beatsPerMeasure: 4, durationSec: 30 };
const res = {};
for (const [name, opts] of Object.entries({
  accent: { accent: true, rate: 1, sound: "classic" },
  plain: { accent: false, rate: 2, sound: "wood" },
})) {
  const buf = api.buildMetronomeAudioBuffer(ctx, cfg, opts);
  const [l, r] = buf.chans;
  let sum = 0, sq = 0, nz = 0, same = true;
  for (let i = 0; i < l.length; i++) { sum += l[i]; sq += l[i] * l[i]; if (l[i] !== 0) nz++; if (l[i] !== r[i]) same = false; }
  res[name] = { n: l.length, sum: +sum.toFixed(6), sq: +sq.toFixed(6), nz, same };
}
process.stdout.write(JSON.stringify(res));
""",
    )
    import pytest

    golden = {
        "accent": {"n": 1440000, "sum": 164.471676, "sq": 501.130671, "nz": 143940, "same": True},
        "plain": {"n": 1440000, "sum": 662.311653, "sq": 527.049867, "nz": 102697, "same": True},
    }
    for name, want in golden.items():
        got = result[name]
        assert (got["n"], got["nz"], got["same"]) == (want["n"], want["nz"], want["same"])
        assert got["sum"] == pytest.approx(want["sum"], abs=1e-3)
        assert got["sq"] == pytest.approx(want["sq"], abs=1e-3)
    clicks = (
        Path(__file__).resolve().parents[1] / "ui" / "stem_mixer_component" / "frontend" / "src" / "metronomeClicks.ts"
    ).read_text(encoding="utf-8")
    build = clicks[clicks.find("export function buildMetronomeAudioBuffer") : clicks.find("/** Sparse waveform peaks")]
    assert build.count("new Float32Array") == 0
    assert "const beat = placeClicks(" not in build


def test_frame_height_is_measured_once_per_frame():
    """Each progress tick forced a synchronous layout plus another in rAF (~44 ms per
    load). rAF runs before paint, so one coalesced measurement shows the same height."""
    text = _mixer_main_ts()
    fn = text[text.find("function scheduleFrameHeight(): void {") :]
    fn = fn[: fn.find("\n}\n") + 2]
    assert fn.count("Streamlit.setFrameHeight()") == 1
    assert "if (frameHeightQueued) return;" in fn
    assert "requestAnimationFrame(" in fn


def test_click_track_is_built_in_its_own_task():
    """Stems from the cache and the click-track synth ran as one ~65 ms task; yielding
    once keeps each piece under the 50 ms long-task line."""
    text = _mixer_main_ts()
    load = text[text.find("async loadStems(") : text.find("/** Hot-swap one stem buffer")]
    yield_at = load.find("if (deferred.length) await new Promise((resolve) => setTimeout(resolve, 0));")
    assert yield_at != -1
    assert yield_at < load.find("for (const stem of deferred) {")


def test_player_bar_is_built_and_never_outlives_the_mixer():
    """Play scrolls out of view with the mixer, so a bar is pinned to the host page.
    The host page must hide it as soon as the mixer iframe is gone."""
    root = Path(__file__).resolve().parents[1] / "ui" / "stem_mixer_component" / "frontend"
    source = (root / "src" / "miniPlayer.ts").read_text(encoding="utf-8")
    assert 'body:not(:has(iframe[src*="stem_mixer"])) #${BAR_ID} { display: none; }' in source
    assert "bar.remove();" in source[source.find('"pagehide"') :]
    bundles = [p.read_text(encoding="utf-8") for p in (root / "build" / "assets").glob("*.js")]
    assert any("att-mini-player" in text for text in bundles)


def test_player_bar_toggles_play_and_skips_five_seconds():
    """The pinned bar is a player: pause the song, or move five seconds either way."""
    root = Path(__file__).resolve().parents[1] / "ui" / "stem_mixer_component" / "frontend"
    source = (root / "src" / "miniPlayer.ts").read_text(encoding="utf-8")
    main = (root / "src" / "main.ts").read_text(encoding="utf-8")
    assert 'aria-label="Back 5 seconds"' in source
    assert 'aria-label="Forward 5 seconds"' in source
    assert "actions.skip(-5)" in source
    assert "actions.skip(5)" in source
    assert ">Play</button>" not in source
    assert 'aria-pressed' in source
    wired = main[main.find("createMiniPlayer({") : main.find("formatTime,")]
    assert "skip:" in wired
    bundles = [p.read_text(encoding="utf-8") for p in (root / "build" / "assets").glob("*.js")]
    assert any("Back 5 seconds" in text for text in bundles)


def test_practice_seek_is_not_pulled_back_by_the_video():
    """A section, chord or lyric click left the seek unowned, so the video, still at the
    old time, dragged the song back to it."""
    text = _mixer_main_ts()
    body = text[text.find("function seekPractice(") :]
    body = body[: body.find("\n}\n")]
    assert 'syncOrigin = "audio";' in body
    assert body.find('syncOrigin = "audio";') < body.find("engine.seek(")


def test_a_playing_loop_is_shown_and_the_video_stays_inside_it():
    """The stems cannot leave a loop, so following the video out of it froze the clock,
    and a saved loop was only visible in the Practice panel under every track."""
    text = _mixer_main_ts()
    assert 'if (decision === "seek-stems" && !loopExcludes(picture)) {' in text
    assert 'id="loop-readout"' in text


def test_tab_measures_keep_their_lines_when_edited():
    """A measure is six lines; a one-line input joined them into one."""
    text = _mixer_main_ts()
    assert '<textarea class="tab-edit"' in text
    assert '<input class="tab-edit"' not in text


def test_unlabeled_mixer_markings_explain_themselves_on_hover():
    """New users could not tell what "0.0", "C", M, S or the click options meant."""
    main = (
        Path(__file__).resolve().parents[1]
        / "ui/stem_mixer_component/frontend/src/main.ts"
    ).read_text(encoding="utf-8")
    assert 'class="vol-val stem-db" title="Volume in dB. 0.0 is the original level."' in main
    assert 'id="master-vol-val" class="stem-db" title="Volume in dB. 0.0 is the original level."' in main
    assert "C is center; L and R lean left or right" in main
    # Set when drawn and again on every toggle, so the hover text never goes stale.
    assert main.count("muteTitle(muted)") == 2
    assert main.count("soloTitle(soloed)") == 2
    assert "Louder click on the first beat of each bar" in main
    assert "metroRateTitle(r)" in main


def test_bar_ruler_forgets_its_old_width_before_measuring():
    """The ruler copied the wave's pixel width, which held the rows open; after the
    window shrank, the wave measured the old width again and the rows stayed cut off."""
    main = (
        Path(__file__).resolve().parents[1]
        / "ui/stem_mixer_component/frontend/src/main.ts"
    ).read_text(encoding="utf-8")
    body = main[main.find("function paintBarRuler") :]
    body = body[: body.find("\nfunction ", 1)]
    reset = body.find('ruler.style.width = "";')
    measure = body.find("wave?.offsetWidth")
    assert -1 < reset < measure


def _contrast(a: str, b: str) -> float:
    def lum(hex_color: str) -> float:
        rgb = [int(hex_color.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_light_theme_waveforms_clear_the_graphics_contrast_minimum():
    """The button amber was 1.77:1 on cream, so waveforms and sliders looked washed out."""
    from ui.theme_presets import TYRIAN_BASE_DARK, TYRIAN_BASE_LIGHT, YELLOW_ORANGE

    light = TYRIAN_BASE_LIGHT
    assert _contrast(light["--color-waveform-fill"], light["--color-bg-deepest"]) >= 3.0
    # Dark mode is unchanged, and names it so a switch from light never keeps the deep amber.
    assert TYRIAN_BASE_DARK["--color-waveform-fill"] == YELLOW_ORANGE
    main = _mixer_main_ts()
    assert "--waveform-fill:var(--color-waveform-fill, ${primary})" in main
    css = _mixer_src("style.css")
    assert "background: var(--waveform-fill, var(--primary));" in css
