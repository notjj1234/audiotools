"""Nothing on screen may move or flash while a page or the mixer mounts."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")
ISOLATE = (ROOT / "ui" / "pages" / "isolate.py").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    start = APP.find(selector)
    assert start != -1, selector
    return APP[start : APP.find("}", start)]


def test_isolation_padding_applies_as_soon_as_the_title_exists():
    """The rule waited for the tab strip, so the title painted at 96px then jumped to 56."""
    rule = _rule(".stApp [data-testid=\"stMainBlockContainer\"]")
    assert "padding-top: 2rem !important" in rule
    main = ISOLATE[ISOLATE.find("\ndef main() -> None:") :]
    title = main.find('st.title("Audio Isolation"')
    assert -1 < main.find('st.container(key="isolate_page_title")') < title


def test_nav_overlay_never_takes_a_page_slot():
    """Its slot cost a 16px flex gap that vanished when the run ended."""
    rule = _rule('[data-testid="stElementContainer"]:has(.audiotools-global-loading-root)')
    assert '[data-testid="stElementContainer"]:has(.audiotools-mode-switch)' in rule
    assert "position: absolute !important" in rule


def test_sticky_chrome_row_reserves_its_final_height():
    rule = _rule('.st-key-isolate_sticky_chrome [data-testid="stHorizontalBlock"]')
    assert "min-height: 56px" in rule


def test_mounting_mixer_fills_the_window():
    """At 280px the tools below flashed into view on every mix switch."""
    rule = _rule('iframe[title*="stem_mixer"][height="0"]')
    assert "min-height: 100vh !important" in rule


def test_iframes_are_transparent_until_the_theme_arrives():
    """The old fallback flashed dark green (#141a14) on the navy page."""
    for name in ("stem_mixer_component", "mix_tabs_component", "region_picker_component"):
        css = (ROOT / "ui" / name / "frontend" / "src" / "iframe-theme.css").read_text(encoding="utf-8")
        assert "var(--color-bg-deep, transparent)" in css, name
        built = list((ROOT / "ui" / name / "frontend" / "build" / "assets").glob("*.css"))
        assert built and not any("var(--color-bg-deep, #141a14)" in p.read_text(encoding="utf-8") for p in built), name


def test_load_bar_keeps_its_slot_when_hidden():
    css = (ROOT / "ui" / "stem_mixer_component" / "frontend" / "src" / "style.css").read_text(encoding="utf-8")
    rule = css[css.find(".mixer-load[hidden] {") :]
    rule = rule[: rule.find("}")]
    assert "visibility: hidden" in rule and "display: none" not in rule


def test_component_skeleton_never_pushes_its_iframe():
    """Streamlit's grey bar sat above the Home view for a few frames: a 40px jump."""
    rule = _rule('[data-testid="stElementContainer"]:has([data-testid="stCustomComponentV1"]) [data-testid="stSkeleton"]')
    assert "display: none !important" in rule


def test_upload_box_mounts_in_its_wide_layout():
    """Streamlit paints the stacked layout first, then measures and flips (~30px)."""
    start = APP.find("@media (min-width: 900px) {\n    [data-testid=\"stFileUploaderDropzone\"]")
    assert start != -1
    rule = APP[start : APP.find("}", start)]
    assert ':has([data-testid="stFileUploaderDropzoneInstructions"])' in rule
    assert "flex-direction: row !important" in rule


def test_column_rows_hide_leftovers_from_the_previous_view():
    """Only columns belong in a column row. A caption from the upload view stayed in
    the song bar's row until the run ended (39px)."""
    rule = _rule('[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]) > [data-testid="stElementContainer"]')
    assert "display: none !important" in rule


def test_nothing_above_the_mixer_changes_its_page_position():
    """Streamlit rebuilds an iframe whose position changes. Pro's title row, the Open...
    list or a notice appearing above the mixer reloaded it and stopped playback."""
    ws = ISOLATE[ISOLATE.find("def _render_mixer_workspace") :]
    ws = ws[: ws.find("\ndef ")]
    before = ws[: ws.find("    _mixer_and_downloads_fragment(")]
    head = before.find('head = st.container(key="isolate_mix_head")')
    assert head != -1
    for call in (
        "_render_listening_switcher(owner, rows)",
        "_render_mixer_region_caption(base_name)",
        "st.info(",
        "_render_guitar_split_controls(stem_paths",
    ):
        at = before.find(call)
        assert at > head, call
        assert "with head, song_menu:" in before[:at].rsplit("\n\n", 1)[-1], call


def test_mix_tabs_iframe_and_queue_button_share_one_baseline():
    """Inline iframe baseline gap and full-height border stepped the sticky strip vs Queue."""
    iframe_rule = _rule('.st-key-isolate_mix_tabs_strip [data-testid="stCustomComponentV1"] iframe')
    assert "display: block !important" in iframe_rule
    assert "height: 48px !important" in iframe_rule

    queue_btn_rule = _rule(
        '[data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button'
    )
    assert ".st-key-isolate_queue_toggle button" in queue_btn_rule
    assert "padding-top: 6px !important" in queue_btn_rule
    assert "border-left: none !important" in queue_btn_rule

    hairline_rule = _rule(
        '[data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button::before'
    )
    assert ".st-key-isolate_queue_toggle button::before" in hairline_rule
    assert "width: 1px" in hairline_rule
