"""Streamlit entrypoint — multipage router."""

from __future__ import annotations

import logging
import os
import sys
import traceback
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st

from ui.common import (
    DATA_DIR,
    desktop_app_version,
    desktop_demo_blurb,
    desktop_edition,
    edition_product_name,
    should_show_global_loading,
)
from ui.update_check import RELEASES_URL, available_update, start_daily_check
from ui.isolate_state import (
    DEBUG_TELEMETRY_UI_KEY,
    ISOLATE_UI_STATE_FILENAME,
    SHELL_VIEW_KEY,
    UI_MODE_KEY,
    UI_MODES,
    load_debug_telemetry_mode,
    load_ui_mode,
    write_debug_telemetry_mode,
    write_ui_mode,
    apply_native_theme,
    build_theme_css_vars,
    get_effective_theme_mode,
    load_theme_state,
)
from ui.satoshi_font import satoshi_font_face_css

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

# Allow `from ui.common import ...` when Streamlit runs from repo root
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _page_icon() -> str | None:
    """Resolve guitar art for the browser tab. Never fall back to an emoji."""
    candidates = [Path(__file__).resolve().parent / "icon.png"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        root = Path(meipass)
        candidates.extend(
            (
                root / "ui" / "icon.png",
                root / "icon.png",
            )
        )
    candidates.append(_REPO_ROOT / "packaging" / "icon.png")
    for path in candidates:
        try:
            if path.is_file():
                return str(path)
        except OSError:
            continue
    return None


_icon = _page_icon()
_APP_VERSION = desktop_app_version()
_EDITION = desktop_edition()
_PRODUCT = edition_product_name(_EDITION)
_WINDOW_PRODUCT = f"{_PRODUCT} Demo" if not getattr(sys, "frozen", False) else _PRODUCT
_DEMO_BLURB = desktop_demo_blurb(_APP_VERSION, _EDITION)
_MENU_ITEMS = {
    "Get help": None,
    "Report a bug": None,
    "About": (
        f"# {_WINDOW_PRODUCT} {_APP_VERSION}\n\n"
        f"{_WINDOW_PRODUCT} separates songs into stems on this computer. "
        "Nothing is sent to an account.\n\n"
        "Legal drafts (Privacy, Terms, Refunds, Cookies) and local data clearing "
        "are under **Settings**. Operator: Orallo John James Dalton Alvarez "
        "(orallojohnjames@gmail.com), Japan. Demo product."
    ),
}
_page_config: dict[str, object] = {
    "page_title": f"{_WINDOW_PRODUCT} {_APP_VERSION}",
    "layout": "wide",
    "menu_items": _MENU_ITEMS,
}
if _icon:
    _page_config["page_icon"] = _icon
try:
    st.set_page_config(**_page_config)
except Exception:
    try:
        st.set_page_config(page_title=f"{_WINDOW_PRODUCT} {_APP_VERSION}", layout="wide")
    except Exception as exc:
        logger.warning("Could not set Streamlit page config: %s", exc)

# client.toolbarMode="minimal" drops Print and Record screen. About stays.
# Settings is added to that same menu by the script below.
# Also: nav user-select (resize highlight), gear instead of running-person,
# no app fade while RUNNING, mixer iframe hit-testing.
# st.html (not st.markdown) — indented HTML in markdown is parsed as a code block.
st.html(
    "<style>\n"
    + satoshi_font_face_css()
    + """
  /* Bundled Satoshi from ui/fonts/ — no CDN. Keeps brand type on-device with
     "processing stays on this computer" (offline-safe; no font phone-home). */
  /* Satoshi on text only — never on Material Icons. A blanket [class*="st-"]
     override made Streamlit ligatures (upload, arrow_right, keyboard_double_*)
     render as overlapping plain text instead of icons. */
  html, body, .stApp {
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
  }
  html, body, .stApp,
  [data-testid="stAppViewContainer"],
  [data-testid="stSidebar"],
  [data-testid="stMarkdownContainer"],
  [data-testid="stCaptionContainer"],
  [data-testid="stWidgetLabel"],
  [data-testid="stCheckbox"],
  [data-testid="stRadio"],
  [data-testid="stTextInput"],
  [data-testid="stNumberInput"],
  [data-testid="stTextArea"],
  [data-testid="stSelectbox"],
  [data-testid="stMultiSelect"],
  [data-testid="stFileUploader"],
  [data-testid="stExpander"],
  [data-testid="stTabs"],
  [data-testid="stButton"],
  [data-testid="stDownloadButton"],
  [data-testid="stSlider"],
  [data-testid="stMetric"],
  [data-testid="stAlert"],
  [data-testid="stToolbar"],
  [data-testid="stHeader"],
  [data-testid="stBottomBlockContainer"],
  section.main,
  button, input, textarea, select, label, p, h1, h2, h3, h4, h5, h6, li, span {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Satoshi", system-ui, sans-serif !important;
  }
  .material-icons,
  .material-icons-outlined,
  .material-icons-round,
  .material-icons-sharp,
  .material-icons-two-tone,
  .material-symbols-outlined,
  .material-symbols-rounded,
  .material-symbols-sharp,
  [data-testid="stIconMaterial"],
  [data-testid^="stExpanderIcon"],
  [data-testid="stExpanderIcon"],
  [data-testid="stIcon"],
  /* Alert/toast/dialog icons are bare spans with their own testids; without
     these the span rule above turns ":material/call_split:" into plain text.
     Inline markdown icons are unlabelled spans (role=img, translate=no).
     Never write a tag (angle brackets) in this CSS: st.html's sanitizer then
     drops the whole style block. */
  [data-testid="stAlertDynamicIcon"],
  [data-testid="stToastDynamicIcon"],
  [data-testid="stDialogIcon"],
  [data-testid="stMetricIcon"],
  [data-testid="stTextInputIcon"],
  [data-testid="stNumberInputIcon"],
  span[role="img"][translate="no"][aria-label$=" icon"] {
    font-family: "Material Symbols Rounded", "Material Symbols Outlined",
      "Material Icons", "Material Icons Outlined" !important;
    font-style: normal !important;
    font-weight: normal !important;
    letter-spacing: normal !important;
    text-transform: none !important;
    white-space: nowrap !important;
    word-wrap: normal !important;
    direction: ltr !important;
    -webkit-font-feature-settings: "liga" !important;
    font-feature-settings: "liga" !important;
    -webkit-font-smoothing: antialiased !important;
  }
  [data-testid="stAppDeployButton"] { display: none !important; }
  .stAppDeployButton { display: none !important; }
  footer { visibility: hidden; height: 0; }

  /* Streamlit hides the sidebar collapse chevron until hover (visibility:hidden).
     Keep it always visible so desktop users do not have to hunt for it. */
  [data-testid="stSidebarCollapseButton"] {
    visibility: visible !important;
  }
  [data-testid="stSidebarCollapseButton"] button,
  [data-testid="stExpandSidebarButton"],
  [data-testid="stExpandSidebarButton"] button {
    opacity: 1 !important;
    color: var(--text-color, inherit) !important;
  }

  /* Sidebar resize drag used to paint a blue text selection across nav +
     Interface + demo caption. Disable selection on the whole sidebar. */
  [data-testid="stSidebar"],
  [data-testid="stSidebar"] * {
    -webkit-user-select: none !important;
    user-select: none !important;
    -webkit-touch-callout: none !important;
  }
  [data-testid="stSidebar"] ::selection {
    background: transparent !important;
    color: inherit !important;
  }
  /* Suppress the click ring, keep the keyboard one: outlining :focus-visible too
     left Tab-key users with no visible caret anywhere in the nav. */
  [data-testid="stSidebarNav"] a:focus:not(:focus-visible),
  [data-testid="stSidebarNav"] li:focus:not(:focus-visible) {
    outline: none !important;
    box-shadow: none !important;
  }
  [data-testid="stSidebarNav"] a:focus-visible,
  [data-testid="stSidebarNav"] li:focus-visible {
    outline: 2px solid var(--color-accent-primary, #f6ad49) !important;
    outline-offset: 2px !important;
  }

  /* Always hide Streamlit's built-in corner status widget / running stick-men.
     A single centered circle is the one and only loading indicator. */
  [data-testid="stStatusWidget"],
  [data-testid="stStatusWidgetRunningManIcon"],
  [data-testid="stStatusWidgetRunningIcon"],
  [data-testid="stStatusWidgetNewYearsIcon"] {
    display: none !important;
  }

  /* Scrollbars appearing between states shifted the content width ~11px
     (I-634). Reserve the gutter so width never depends on page length. */
  [data-testid="stMain"] {
    scrollbar-gutter: stable;
  }
  /* The collapse chevron sits flush with the rail edge; never let it (or a
     long label) open a sideways scrollbar in the desktop window.
     Streamlit's "scrollbar-gutter: stable both-edges" insets the rail 11px a
     side in Chromium, but the desktop WebKit window ignores it unless the rail
     overflows, so the nav jumped 13px between engines. Fixed padding instead. */
  .stApp section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    overflow-x: hidden !important;
    scrollbar-gutter: auto !important;
    padding-left: 11px !important;
    padding-right: 11px !important;
  }
  /* The opened-file check is a hidden button the focus script clicks; it must
     not take a slot (or a flex gap) in the page. The first selector is the
     fragment's own wrapper (Streamlit 1.61 nests fragments one level). */
  [data-testid="stLayoutWrapper"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"] > .st-key-isolate_opened_audio_watch),
  [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_opened_audio_watch),
  .st-key-isolate_opened_audio_watch {
    display: none !important;
  }
  /* Mix view: Export, More tools and Song studio sections change height at
     the end of the page. Without slack below, a shorter panel clamps the
     scroll and the whole page jumps down under the cursor. */
  .stApp:has(.st-key-isolate_mix_tool) [data-testid="stMainBlockContainer"] {
    padding-bottom: 30vh !important;
  }
  /* An open expander is raised card, so recess fields inside it cleanly. */
  [data-testid="stExpander"] [data-baseweb="select"] > div,
  [data-testid="stExpander"] [data-testid="stSelectbox"] [role="group"],
  [data-testid="stExpander"] [data-testid="stTextInputRootElement"],
  [data-testid="stExpander"] [data-testid="stTextInputRootElement"] input,
  [data-testid="stExpander"] [data-testid="stTextAreaRootElement"],
  [data-testid="stExpander"] [data-testid="stTextAreaRootElement"] textarea,
  [data-testid="stExpander"] [data-testid="stNumberInputContainer"],
  [data-testid="stExpander"] [data-testid="stNumberInputContainer"] input {
    background-color: var(--color-bg-inset, #131315) !important;
  }
  /* Streamlit fades captions to 60%; keep them legible against Studio Dark. */
  body [data-testid="stCaptionContainer"] {
    opacity: 0.92;
  }
  /* Selected segment / pill: neutral Apple elevated segment with crisp border. */
  [data-testid="stButtonGroup"] button[aria-checked="true"] {
    background-color: var(--color-bg-highlight, #323236) !important;
    border-color: var(--color-accent-primary, #F6AD49) !important;
    color: var(--color-text-primary, #F5F5F7) !important;
  }
  /* Streamlit's 6rem top padding plus empty style containers left ~150px of
     dead space above the title (I-634). Every page, so the title holds still
     when moving between them; Home sets its own. */
  .stApp [data-testid="stMainBlockContainer"] {
    padding-top: 2rem !important;
  }
  /* Streamlit's 5rem sides cost a small window a quarter of the mixer. */
  @media (max-width: 1100px) {
    .stApp [data-testid="stMainBlockContainer"] {
      padding-left: 2rem !important;
      padding-right: 2rem !important;
    }
  }
  /* Both overlays are emptied when the run ends; in flow, their flex gap went
     with them and the whole page moved up 16px. */
  [data-testid="stElementContainer"]:has(.audiotools-global-loading-root),
  [data-testid="stElementContainer"]:has(.audiotools-mode-switch) {
    position: absolute !important;
  }
  /* Streamlit's grey bar mounts above a loading component and pushes it down. */
  [data-testid="stElementContainer"]:has([data-testid="stCustomComponentV1"]) [data-testid="stSkeleton"] {
    display: none !important;
  }
  /* Tab PDF: the type list has MIME codes for the macOS file picker, and the
     uploader prints them. The label and caption already say what fits. */
  .st-key-tab_pdf_upload [data-testid="stFileUploaderDropzoneInstructions"] {
    visibility: hidden !important;
  }
  /* The uploader paints stacked, then measures itself and flips to one row.
     Empty state only: a staged file draws its chip inside the zone. */
  @media (min-width: 900px) {
    [data-testid="stFileUploaderDropzone"]:has([data-testid="stFileUploaderDropzoneInstructions"]) {
      flex-direction: row !important;
    }
  }
  /* Streamlit keeps the previous view's elements until the run ends. Only
     columns belong directly in a column row. */
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]) > [data-testid="stElementContainer"] {
    display: none !important;
  }

  /* Motion grammar: 120 / 200 / 320 ms, ease-out-quart, opacity + transform
     only. One shared dim-in keyframe (it was defined in two overlays). */
  :root {
    --att-ease: cubic-bezier(0.25, 1, 0.5, 1);
    --att-dur-fast: 120ms;
    --att-dur: 200ms;
    --att-dur-slow: 320ms;
  }
  @keyframes audiotools-dim-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes att-rise-in {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: none; }
  }
  /* Panels that mount on a click, never ones a poll repaints. */
  .st-key-isolate_mix_tool_panel,
  .st-key-isolate_queue_float {
    animation: att-rise-in var(--att-dur) var(--att-ease) both;
  }
  [data-testid="stMain"] button {
    transition: background-color var(--att-dur-fast) var(--att-ease),
      border-color var(--att-dur-fast) var(--att-ease),
      color var(--att-dur-fast) var(--att-ease);
  }
  [data-testid="stMain"] button:focus-visible {
    outline: 2px solid var(--color-accent-primary, #f6ad49) !important;
    outline-offset: 2px;
  }
  [data-testid="stMain"] ::selection {
    background: rgba(246, 173, 73, 0.35);
  }
  /* Time and percent text must not change width as digits tick. */
  .st-key-isolate_status_strip,
  .st-key-isolate_queue_float,
  .st-key-att_analysis_status_slot {
    font-variant-numeric: tabular-nums;
  }
  /* The Queue panel already lists a failure; do not stack the strip on it. */
  .stApp:has(.st-key-isolate_queue_float) [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_status_strip),
  .stApp:has(.st-key-isolate_queue_float) .st-key-isolate_status_strip {
    display: none !important;
  }
  @media (prefers-reduced-motion: reduce) {
    .st-key-isolate_mix_tool_panel,
    .st-key-isolate_queue_float {
      animation: none !important;
    }
    [data-testid="stMain"] button {
      transition: none !important;
    }
  }

  /* Home removes the page padding and gaps; the error page needs both. */
  .stApp [data-testid="stMain"] [data-testid="stVerticalBlock"].st-key-att_page_error.st-key-att_page_error {
    width: min(720px, 100%);
    padding: 48px 24px !important;
    gap: 16px !important;
  }

  /* Working state: one centred card with a fixed minimum height, so stage and
     ETA changes never resize it (I-635). */
  .st-key-isolate_working_card {
    width: min(640px, 100%);
    min-height: 196px;
    margin: 24px auto 4px !important;
  }
  /* Streamlit's own menu: Settings is in the sidebar, the rest is not ours. */
  [data-testid="stMainMenu"] {
    display: none !important;
  }
  /* Streamlit's "Press Enter to submit form" hint; every form has its own button. */
  [data-testid="InputInstructions"] {
    display: none !important;
  }
  [data-testid="stMain"] [data-testid="stHeading"] h1 {
    font-size: 1.35rem !important;
    font-weight: 600 !important;
    letter-spacing: -0.02em !important;
    line-height: 1.25 !important;
    padding: 0.1rem 0 0.25rem !important;
  }
  .st-key-isolate_page_title [data-testid="stHeading"] h1 {
    font-size: 1.25rem !important;
    padding: 0 0 0.15rem !important;
    margin: 0 !important;
  }
  /* Song options floats over the mixer's title line and takes no room of its own. */
  [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_mix_head),
  .st-key-isolate_song_options {
    position: relative;
    z-index: 70;
  }
  .st-key-isolate_mix_head,
  .st-key-isolate_mix_head [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_song_options),
  .st-key-isolate_song_options {
    height: 0 !important;
    min-height: 0 !important;
    gap: 0 !important;
    overflow: visible !important;
  }
  .st-key-isolate_song_options [data-testid="stPopover"] {
    position: absolute;
    right: 0;
    top: 12px;
    width: auto !important;
  }
  /* Section headings: one step down from the page title, so the
     page reads as title, then sections, then controls. */
  [data-testid="stMain"] [data-testid="stHeading"] :is(h2, h3) {
    font-size: 1.125rem !important;
    font-weight: 600 !important;
    letter-spacing: -0.015em !important;
    line-height: 1.3 !important;
  }

  /* Choose step: Back + Separate stick to the bottom of the pane (I-635). Sticky
     goes on the wrapper whose parent is the tall page block. */
  [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_separate_bar) {
    position: sticky !important;
    bottom: 0;
    z-index: 70;
  }
  .st-key-isolate_separate_bar {
    background: var(--color-bg-deepest, #1C1C1E);
    border-top: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.09));
    padding: 12px 0 16px;
    margin-top: 8px;
  }
  .st-key-isolate_separate_bar [data-testid="stCaptionContainer"] {
    margin: 0;
  }

  /* Key-and-chord progress floats bottom-right, out of page flow (I-628). */
  [data-testid="stLayoutWrapper"]:has(> .st-key-att_analysis_status_slot),
  .st-key-att_analysis_status_slot {
    position: fixed !important;
    right: 24px;
    bottom: 24px;
    z-index: 999990;
    width: min(360px, calc(100vw - 48px));
    margin: 0 !important;
  }
  .st-key-att_analysis_status_slot .att-analysis-status {
    margin: 0;
    box-shadow: 0 8px 24px rgba(10, 16, 32, 0.45);
  }
  .stApp:has(.st-key-isolate_status_strip) [data-testid="stLayoutWrapper"]:has(> .st-key-att_analysis_status_slot),
  .stApp:has(.st-key-isolate_status_strip) .st-key-att_analysis_status_slot {
    bottom: 152px;
  }

  /* Streamlit 1.55+ stale-element fade (real click/rerun dim, not .stApp):
     suppress it so ordinary interactions never flash. The intentional
     full-page loading overlay is gated separately by the pages. */
  [data-testid="stElementContainer"][data-stale="true"],
  .stElementContainer[data-stale="true"],
  [data-stale="true"] {
    opacity: 1 !important;
    filter: none !important;
    transition: none !important;
    animation: none !important;
  }

  /* Theme uses the same orange for primaryColor and textColor. Streamlit then
     paints primary form-submit labels in textColor on a primaryColor fill —
     "Search" in the YouTube dialog becomes invisible. Force contrast. */
  [data-testid="stFormSubmitButton"] button,
  [data-testid="stFormSubmitButton"] button p,
  [data-testid="stFormSubmitButton"] button span,
  [data-testid="stFormSubmitButton"] button div {
    color: #141416 !important;
    -webkit-text-fill-color: #141416 !important;
    opacity: 1 !important;
  }
  [data-testid="stFormSubmitButton"] button {
    min-width: 5.5rem !important;
    white-space: nowrap !important;
  }

  /* Subtle iOS-adjacent button press/hover. Transform + opacity only.
     Do not put transition on wrappers (sticky chrome / queue float). */
  [data-testid="stButton"] button,
  [data-testid="stDownloadButton"] button,
  [data-testid="stFormSubmitButton"] button,
  [data-testid="stPopover"] button {
    transform-origin: center;
    transition:
      transform 90ms cubic-bezier(0.25, 0.1, 0.25, 1),
      opacity 150ms cubic-bezier(0.25, 0.1, 0.25, 1);
  }
  [data-testid="stButton"] button:hover:not(:disabled),
  [data-testid="stDownloadButton"] button:hover:not(:disabled),
  [data-testid="stFormSubmitButton"] button:hover:not(:disabled),
  [data-testid="stPopover"] button:hover:not(:disabled) {
    opacity: 0.92 !important;
  }
  [data-testid="stButton"] button:active:not(:disabled),
  [data-testid="stDownloadButton"] button:active:not(:disabled),
  [data-testid="stFormSubmitButton"] button:active:not(:disabled),
  [data-testid="stPopover"] button:active:not(:disabled) {
    transform: scale(0.97) !important;
    opacity: 0.88 !important;
  }
  /* The fill and text rules repaint every button, so a disabled one looked
     exactly like a live one (only the cursor changed). Dim it instead. */
  [data-testid="stButton"] button:disabled,
  [data-testid="stDownloadButton"] button:disabled,
  [data-testid="stFormSubmitButton"] button:disabled,
  [data-testid="stPopover"] button:disabled {
    opacity: 0.45 !important;
  }
  /* Faded amber reads brown over dark surfaces, so a disabled primary drops to
     the raised control fill with muted text instead. */
  button[data-testid="stBaseButton-primary"]:disabled,
  button[data-testid="stBaseButton-primaryFormSubmit"]:disabled {
    background-color: var(--color-bg-raised, #262629) !important;
    border-color: var(--color-border-subtle, rgba(255, 255, 255, 0.09)) !important;
    opacity: 0.6 !important;
  }
  button[data-testid="stBaseButton-primary"]:disabled,
  button[data-testid="stBaseButton-primary"]:disabled p,
  button[data-testid="stBaseButton-primaryFormSubmit"]:disabled,
  button[data-testid="stBaseButton-primaryFormSubmit"]:disabled p {
    color: var(--color-text-muted, #98989D) !important;
    -webkit-text-fill-color: var(--color-text-muted, #98989D) !important;
  }
  @media (prefers-reduced-motion: reduce) {
    [data-testid="stButton"] button,
    [data-testid="stDownloadButton"] button,
    [data-testid="stFormSubmitButton"] button,
    [data-testid="stPopover"] button {
      transition: none;
      transform: none;
    }
    [data-testid="stButton"] button:hover:not(:disabled),
    [data-testid="stDownloadButton"] button:hover:not(:disabled),
    [data-testid="stFormSubmitButton"] button:hover:not(:disabled),
    [data-testid="stPopover"] button:hover:not(:disabled),
    [data-testid="stButton"] button:active:not(:disabled),
    [data-testid="stDownloadButton"] button:active:not(:disabled),
    [data-testid="stFormSubmitButton"] button:active:not(:disabled),
  [data-testid="stPopover"] button:active:not(:disabled) {
    transform: none;
    opacity: 1;
  }
  }

  /* Keyboard focus on the same controls. Mouse clicks stay unringed. */
  [data-testid="stButton"] button:focus-visible,
  [data-testid="stDownloadButton"] button:focus-visible,
  [data-testid="stFormSubmitButton"] button:focus-visible,
  [data-testid="stPopover"] button:focus-visible,
  [data-testid="stSidebarCollapseButton"] button:focus-visible,
  [data-testid="stExpandSidebarButton"]:focus-visible,
  [data-testid="stExpandSidebarButton"] button:focus-visible {
    outline: 2px solid var(--color-accent-primary, #f6ad49) !important;
    outline-offset: 2px !important;
  }

  /* Job progress fills ease instead of jumping in whole percents. */
  [data-testid="stProgress"] [role="progressbar"] > div,
  [data-testid="stProgressBar"] > div {
    transition: width 200ms cubic-bezier(0.22, 1, 0.36, 1);
  }
  @media (prefers-reduced-motion: reduce) {
    [data-testid="stProgress"] [role="progressbar"] > div,
    [data-testid="stProgressBar"] > div {
      transition: none;
    }
  }

  /* Never let any running mask steal mixer clicks */
  div[data-testid="stDecoration"],
  .stApp > .element-container:has(+ iframe),
  [class*="stAppRunning"],
  [class*="app-running"],
  .stSpinnerOverlay {
    pointer-events: none !important;
  }

  /* Hide leftover heading permalinks (chain-link). Section help uses help= tooltips. */
  [data-testid="stHeaderActionElements"] a[href^="#"],
  [data-testid="stMarkdownContainer"] a[href^="#"].headerlink {
    display: none !important;
  }
  /* Title + help icon share one center line. vertical-align:middle on the
     action span sits the ? above a large heading's cap height. */
  [data-testid="stHeadingWithActionElements"] :is(h1, h2, h3) {
    display: flex !important;
    align-items: center !important;
    flex-wrap: wrap !important;
    gap: 0.35rem !important;
  }
  [data-testid="stHeadingWithActionElements"] [data-testid="stHeaderActionElements"],
  [data-testid="stHeadingWithActionElements"] [data-testid="stTooltipIcon"] {
    display: inline-flex !important;
    align-items: center !important;
    align-self: center !important;
    margin: 0 !important;
    line-height: 0 !important;
    vertical-align: middle !important;
  }

  /* Mixer iframe: full hit target for Play/Pause (not just the border) */
  [data-testid="stCustomComponentV1"] {
    pointer-events: auto !important;
    position: relative !important;
    z-index: 60 !important;
  }
  iframe[title*="stem_mixer"],
  iframe[title*="Stem mixer"],
  iframe[title*="stem_mixer_component"] {
    pointer-events: auto !important;
    position: relative !important;
    z-index: 60 !important;
    min-height: 280px !important;
  }
  /* Still mounting (no height reported): fill the window, so the tools below
     do not flash into view on every mix switch. */
  iframe[title*="stem_mixer"][height="0"] {
    min-height: 100vh !important;
  }
  /* Reserve the mixer's smallest real height (2 stems + click ≈ 547px) before
     the iframe reports in. It mounted at 0px and pushed everything below it
     down by its full height (I-630). Taller mixes still grow past this. */
  [data-testid="stElementContainer"]:has(iframe[title*="stem_mixer"]) {
    min-height: 520px;
  }

  /* Isolate sticky chrome: Home|mix|+ with Queue/Refresh. The page title
     sits above this block and scrolls away. Sticky must be on an ancestor
     whose PARENT is the tall page vertical block (stLayoutWrapper /
     stElementContainer). Sticky on the keyed block alone fails: its parent
     is only as tall as the chrome, so it scrolls away immediately.
     top clears Streamlit's overlay header so the tab row is not covered.
     Status strip paints below chrome (not sticky) so it never splits the header. */
  [data-testid="stLayoutWrapper"]:has(.st-key-isolate_sticky_chrome),
  [data-testid="stElementContainer"]:has(.st-key-isolate_sticky_chrome),
  [data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-isolate_sticky_chrome) {
    position: sticky !important;
    top: 3.75rem !important;
    z-index: 90 !important;
    background: var(--color-bg-deepest, #1C1C1E) !important;
    padding-bottom: 0 !important;
    margin-bottom: 0 !important;
  }
  .st-key-isolate_sticky_chrome,
  div[class*="st-key-isolate_sticky_chrome"] {
    background: var(--color-bg-deepest, #1C1C1E) !important;
  }
  /* Buttons paint before the tab strip iframe: hold the row at its final height. */
  .st-key-isolate_sticky_chrome [data-testid="stHorizontalBlock"] {
    min-height: 56px;
  }
  /* 0-height scroll helper must not reserve a blank strip under the title. */
  .st-key-isolate_sticky_chrome [data-testid="stCustomComponentV1"]:has(iframe[height="0"]),
  div[class*="st-key-isolate_sticky_chrome"] [data-testid="stCustomComponentV1"]:has(iframe[height="0"]) {
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
    border: none !important;
  }
  .st-key-isolate_sticky_chrome iframe[height="0"],
  div[class*="st-key-isolate_sticky_chrome"] iframe[height="0"] {
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    display: block !important;
    border: none !important;
  }
  /* Collapse residual gap under sticky chrome before Upload / mix content. */
  [data-testid="stLayoutWrapper"]:has(.st-key-isolate_sticky_chrome) + [data-testid="stLayoutWrapper"],
  [data-testid="stElementContainer"]:has(.st-key-isolate_sticky_chrome) + [data-testid="stElementContainer"],
  [data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-isolate_sticky_chrome)
    + [data-testid="stVerticalBlockBorderWrapper"] {
    margin-top: 0 !important;
  }
  /* Job status floats bottom-right, out of page flow, so a job starting,
     finishing or failing never pushes the page (I-628). The key-and-chord
     notice stacks above it when both show. */
  [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_status_strip),
  .st-key-isolate_status_strip,
  div[class*="st-key-isolate_status_strip"] {
    position: fixed !important;
    right: 24px;
    bottom: 24px;
    z-index: 999980;
    width: min(440px, calc(100vw - 48px));
    margin: 0 !important;
  }
  /* Opaque frosted panel: the page showed through, so neither could be read. */
  .st-key-isolate_status_strip {
    background: color-mix(in srgb, var(--color-bg-raised, #262629) 92%, transparent);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.09));
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.44);
    border-radius: 12px;
  }
  /* Clear of the Back and Separate bar, which it used to cover. */
  .stApp:has(.st-key-isolate_separate_bar) [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_status_strip),
  .stApp:has(.st-key-isolate_separate_bar) .st-key-isolate_status_strip {
    bottom: 96px;
  }
  /* A failure is taller than a progress line; the key-and-chord notice goes above it. */
  .stApp:has(.st-key-isolate_status_strip [class*="st-key-isolate_retry_"]) [data-testid="stLayoutWrapper"]:has(> .st-key-att_analysis_status_slot),
  .stApp:has(.st-key-isolate_status_strip [class*="st-key-isolate_retry_"]) .st-key-att_analysis_status_slot {
    bottom: 216px;
  }

  /* Moises Home|mix|+ strip: sits inside sticky chrome (no separate sticky top). */
  .st-key-isolate_mix_tabs_strip,
  div[class*="st-key-isolate_mix_tabs_strip"] {
    position: relative !important;
    z-index: 1 !important;
    background: var(--color-bg-deepest, #1C1C1E) !important;
    height: 48px !important;
    min-height: 48px !important;
    max-height: 48px !important;
    line-height: 0 !important;
    padding-top: 0 !important;
    padding-bottom: 0 !important;
    margin-top: 0 !important;
    margin-bottom: 0 !important;
  }
  /* Streamlit can leave leftover custom-component iframes when keys change. */
  .st-key-isolate_mix_tabs_strip [data-testid="stCustomComponentV1"]:not(:last-of-type),
  div[class*="st-key-isolate_mix_tabs_strip"] [data-testid="stCustomComponentV1"]:not(:last-of-type) {
    display: none !important;
    height: 0 !important;
    max-height: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
  }
  .st-key-isolate_mix_tabs_strip [data-testid="stCustomComponentV1"]:last-of-type,
  div[class*="st-key-isolate_mix_tabs_strip"] [data-testid="stCustomComponentV1"]:last-of-type {
    height: 48px !important;
    min-height: 48px !important;
    max-height: 48px !important;
    line-height: 0 !important;
    font-size: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
  }
  /* HTML iframes default to inline/baseline, leaving a descender gap under the 48px bar. */
  .st-key-isolate_mix_tabs_strip [data-testid="stCustomComponentV1"] iframe,
  div[class*="st-key-isolate_mix_tabs_strip"] iframe {
    display: block !important;
    vertical-align: top !important;
    min-height: 0 !important;
    height: 48px !important;
    max-height: 48px !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
  }

  /* YouTube search dialog: blur + dim the page behind the centered modal */
  [data-testid="stDialog"] {
    backdrop-filter: blur(6px) !important;
    -webkit-backdrop-filter: blur(6px) !important;
    background-color: rgba(15, 23, 42, 0.42) !important;
  }

  /* Refresh + Queue sit on the mix-tabs row (visible sticky band).
     Match both Lite (Queue only) and Pro (Queue + Refresh).
     The open Queue card is position:fixed; its in-flow wrapper must not
     stretch this row, or Refresh drops below Queue while a job is open.
     Action columns stay content-sized so "Refresh" / "Queue (N)" never
     letter-wrap when the window shrinks; the tab strip flexes instead. */
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) {
    align-items: center !important;
    overflow: visible !important;
    flex-wrap: nowrap !important;
    gap: 0 !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stColumn"],
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="column"] {
    display: flex !important;
    align-items: center !important;
    overflow: visible !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="stColumn"]:has(.st-key-isolate_mix_tabs_strip),
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="column"]:has(.st-key-isolate_mix_tabs_strip) {
    flex: 1 1 auto !important;
    min-width: 0 !important;
    width: auto !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="stColumn"]:has(.st-key-isolate_mix_tabs_strip) :is(
      [data-testid="stVerticalBlock"],
      [data-testid="stElementContainer"],
      [data-testid="stLayoutWrapper"]
    ) {
    gap: 0 !important;
    margin-top: 0 !important;
    margin-bottom: 0 !important;
    padding-top: 0 !important;
    padding-bottom: 0 !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="stColumn"]:has(.st-key-isolate_queue_toggle_slot),
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="column"]:has(.st-key-isolate_queue_toggle_slot),
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="stColumn"]:has(.st-key-isolate_refresh),
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot))
    [data-testid="column"]:has(.st-key-isolate_refresh) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 6.25rem !important;
    max-width: none !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stLayoutWrapper"],
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stElementContainer"],
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stVerticalBlockBorderWrapper"] {
    overflow: visible !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stVerticalBlock"]:has(.st-key-isolate_queue_float) {
    gap: 0 !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) :is(
    [data-testid="stElementContainer"],
    [data-testid="stLayoutWrapper"],
    [data-testid="stVerticalBlockBorderWrapper"]
  ):has(.st-key-isolate_queue_float):not(:has(.st-key-isolate_queue_toggle)) {
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
    border: none !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle_slot,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stElementContainer"]:has(.st-key-isolate_refresh),
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) [data-testid="stElementContainer"]:has(.st-key-isolate_queue_toggle_slot) {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    width: auto !important;
    min-width: 6.25rem !important;
    margin-top: 0 !important;
    margin-bottom: 0 !important;
    padding-top: 0 !important;
    padding-bottom: 0 !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button {
    position: relative !important;
    box-sizing: border-box !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    line-height: 20px !important;
    /* Same height as the mix-tabs iframe so tops/bottoms share one hairline. */
    height: 48px !important;
    min-height: 48px !important;
    width: auto !important;
    min-width: 6.25rem !important;
    max-width: none !important;
    margin: 0 !important;
    padding-top: 6px !important;
    padding-bottom: 0 !important;
    padding-left: 0.85rem !important;
    padding-right: 0.85rem !important;
    border-radius: 0 !important;
    border: none !important;
    border-left: none !important;
    border-bottom: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.09)) !important;
    background: var(--color-bg-deepest, #1C1C1E) !important;
    color: var(--color-text-secondary, #C7C7CC) !important;
    font-size: 0.8125rem !important;
    font-weight: 500 !important;
    white-space: nowrap !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button::before,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button::before {
    content: "";
    position: absolute;
    left: 0;
    top: 15px;
    bottom: 10px;
    width: 1px;
    background: var(--color-border-subtle, rgba(255, 255, 255, 0.09));
    pointer-events: none;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button:hover:not(:disabled)::before,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button:hover:not(:disabled)::before,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button[data-testid="stBaseButton-primary"]::before {
    opacity: 0;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button:hover:not(:disabled),
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button:hover:not(:disabled) {
    background: var(--color-bg-raised, #262629) !important;
    color: var(--color-text-primary, #F5F5F7) !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button[data-testid="stBaseButton-primary"] {
    background: var(--color-bg-raised, #262629) !important;
    color: var(--color-accent-primary, #f6ad49) !important;
    border-bottom: 2px solid var(--color-accent-primary, #f6ad49) !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button[data-testid="stBaseButton-primary"] p {
    color: var(--color-accent-primary, #f6ad49) !important;
  }
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button p,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button p,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_refresh button div,
  [data-testid="stHorizontalBlock"]:is(:has(.st-key-isolate_refresh), :has(.st-key-isolate_queue_toggle_slot)) .st-key-isolate_queue_toggle button div {
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    height: 100% !important;
    margin: 0 !important;
    line-height: 20px !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: clip !important;
  }

  /* URL + Search row (YouTube to MP3): keep Search on one line. */
  [data-testid="stHorizontalBlock"]:has(.st-key-yt_audio_search_open_btn)
    [data-testid="stColumn"]:has(.st-key-yt_audio_search_open_btn) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 5.5rem !important;
  }
  .st-key-yt_audio_search_open_btn button,
  [data-testid="stElementContainer"]:has(.st-key-yt_audio_search_open_btn) button {
    white-space: nowrap !important;
    min-width: 5.5rem !important;
  }
  .st-key-yt_audio_search_open_btn button p {
    white-space: nowrap !important;
  }

  /* Isolation Screen 1: stack centered in the main column (below title + sticky
     Home|mix|+ chrome). No viewport lock: locking stMain to 100vh and releasing
     it on Continue reflowed the page (I-634). */
  /* Full-width ancestors so the 40rem stack can sit in the true column center. */
  .stApp:has(.st-key-isolate_source_entry) [data-testid="stElementContainer"]:has(.st-key-isolate_source_entry),
  .stApp:has(.st-key-isolate_source_entry) [data-testid="stLayoutWrapper"]:has(.st-key-isolate_source_entry),
  .stApp:has(.st-key-isolate_source_entry) [data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-isolate_source_entry) {
    width: 100% !important;
    max-width: 100% !important;
  }
  /* One nearest wrapper only — nested :has() min-heights would stack past 100vh. */
  [data-testid="stElementContainer"]:has(> .st-key-isolate_source_entry),
  [data-testid="stLayoutWrapper"]:has(> .st-key-isolate_source_entry),
  [data-testid="stVerticalBlockBorderWrapper"]:has(> .st-key-isolate_source_entry) {
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
    /* Remaining space under Streamlit header + title + sticky Home|mix|+ strip. */
    min-height: calc(100vh - 14.5rem) !important;
  }
  .st-key-isolate_source_entry {
    width: min(35rem, 100%);
    max-width: 35rem;
    margin-left: auto !important;
    margin-right: auto !important;
    padding-bottom: 3rem !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stWidgetLabel"] {
    position: absolute !important;
    width: 1px !important;
    height: 1px !important;
    padding: 0 !important;
    margin: -1px !important;
    overflow: hidden !important;
    clip: rect(0, 0, 0, 0) !important;
    white-space: nowrap !important;
    border: 0 !important;
  }
  /* Recessed macOS Drop Well for local audio/video files. */
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"] {
    box-sizing: border-box !important;
    min-height: 7.25rem !important;
    border-radius: 14px !important;
    border: 1px dashed color-mix(in srgb, var(--color-text-primary, #F5F5F7) 20%, transparent) !important;
    background: var(--color-bg-inset, #131315) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    gap: 1rem !important;
    padding: 1.35rem 1.5rem !important;
    cursor: pointer;
    transition: border-color 140ms ease, background-color 140ms ease !important;
  }
  /* Streamlit's inner row is flex:1 / flex-start. Do not restyle the
     instructions node: a row here puts title + file types on one line.
     Empty state only: once a file is staged (Streamlit 1.61 draws its chip
     inside the zone), this 2.5rem clamp hid the file name. */
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"]:has([data-testid="stFileUploaderDropzoneInstructions"]) > :not(input):not([data-testid="stFileUploaderDropzoneInstructions"]) {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: flex-start !important;
    flex: 0 0 2.5rem !important;
    width: 2.5rem !important;
    min-width: 2.5rem !important;
    max-width: 2.5rem !important;
    height: auto !important;
    margin: 0 !important;
    gap: 0 !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"]:hover {
    border-color: color-mix(in srgb, var(--color-accent-primary, #f6ad49) 65%, var(--color-text-primary, #F5F5F7)) !important;
    background: var(--color-bg-raised, #262629) !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"]:focus-within {
    outline: 2px solid var(--color-accent-primary, #f6ad49) !important;
    outline-offset: 3px !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"]:has([data-testid="stFileUploaderDropzoneInstructions"]) [data-testid="stBaseButton-secondary"] {
    position: relative !important;
    width: 2.5rem !important;
    min-width: 2.5rem !important;
    height: 2.5rem !important;
    min-height: 2.5rem !important;
    padding: 0 !important;
    border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.09)) !important;
    border-radius: 10px !important;
    box-shadow: none !important;
    color: transparent !important;
    background: var(--color-bg-raised, #262629) !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"]:has([data-testid="stFileUploaderDropzoneInstructions"]) [data-testid="stBaseButton-secondary"]::after {
    content: "";
    position: absolute;
    inset: 0;
    margin: auto;
    width: 1.25rem;
    height: 1.25rem;
    background-color: var(--color-accent-primary, #f6ad49);
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='1.85' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4'/%3E%3Cpolyline points='17 8 12 3 7 8'/%3E%3Cline x1='12' x2='12' y1='3' y2='15'/%3E%3C/svg%3E") center / 1.25rem 1.25rem no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='1.85' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4'/%3E%3Cpolyline points='17 8 12 3 7 8'/%3E%3Cline x1='12' x2='12' y1='3' y2='15'/%3E%3C/svg%3E") center / 1.25rem 1.25rem no-repeat;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzone"]:has([data-testid="stFileUploaderDropzoneInstructions"]) [data-testid="stBaseButton-secondary"] * {
    opacity: 0 !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzoneInstructions"] {
    display: flex !important;
    flex: 0 1 auto !important;
    align-self: center !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    justify-content: center !important;
    width: auto !important;
    gap: 0.2rem !important;
    margin: 0 !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzoneInstructions"] > * {
    position: absolute !important;
    width: 1px !important;
    height: 1px !important;
    overflow: hidden !important;
    clip: rect(0, 0, 0, 0) !important;
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzoneInstructions"]::before {
    content: "Drop or select files here";
    font-size: 0.95rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    line-height: 1.3;
    color: var(--color-text-primary, #F5F5F7);
  }
  [class*="st-key-isolate_upload_"] [data-testid="stFileUploaderDropzoneInstructions"]::after {
    content: "MP3, WAV, FLAC, M4A, MP4, MOV, WEBM, MKV";
    font-size: 0.8rem;
    font-weight: 400;
    line-height: 1.35;
    color: var(--color-text-muted, #98989D);
  }
  /* Apple Spotlight / Music search-bar trigger for YouTube (solid hairline, never a dashed dropzone). */
  .st-key-isolate_youtube_search_open_btn button,
  [data-testid="stElementContainer"]:has(.st-key-isolate_youtube_search_open_btn) button {
    box-sizing: border-box !important;
    min-height: 3.5rem !important;
    height: auto !important;
    width: 100% !important;
    border-radius: 12px !important;
    border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.09)) !important;
    background: var(--color-bg-raised, #262629) !important;
    color: var(--color-text-primary, #F5F5F7) !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: flex-start !important;
    gap: 0.85rem !important;
    padding: 0.7rem 1.15rem !important;
    white-space: normal !important;
    font-size: 0.9375rem !important;
    font-weight: 500 !important;
    box-shadow: none !important;
  }
  .st-key-isolate_youtube_search_open_btn button > * {
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    justify-content: center !important;
    width: auto !important;
    min-width: 0 !important;
    height: auto !important;
    flex: 1 1 auto !important;
    margin: 0 !important;
  }
  .st-key-isolate_youtube_search_open_btn button::before {
    content: "";
    width: 1.25rem;
    height: 1.25rem;
    flex: 0 0 1.25rem;
    background-color: var(--color-text-muted, #98989D);
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cline x1='21' x2='16.65' y1='21' y2='16.65'/%3E%3C/svg%3E") center / 1.15rem 1.15rem no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cline x1='21' x2='16.65' y1='21' y2='16.65'/%3E%3C/svg%3E") center / 1.15rem 1.15rem no-repeat;
  }
  .st-key-isolate_youtube_search_open_btn button::after {
    content: "";
    width: 0.9rem;
    height: 0.9rem;
    flex: 0 0 0.9rem;
    margin-left: auto;
    background-color: var(--color-text-muted, #98989D);
    opacity: 0.7;
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2.25' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='9 18 15 12 9 6'/%3E%3C/svg%3E") center / 0.9rem 0.9rem no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2.25' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='9 18 15 12 9 6'/%3E%3C/svg%3E") center / 0.9rem 0.9rem no-repeat;
  }
  .st-key-isolate_youtube_search_open_btn button:hover {
    border-color: color-mix(in srgb, var(--color-text-primary, #F5F5F7) 20%, transparent) !important;
    background: var(--color-bg-highlight, #323236) !important;
  }
  .st-key-isolate_youtube_search_open_btn button:focus-visible {
    outline: 2px solid var(--color-accent-primary, #f6ad49) !important;
    outline-offset: 3px !important;
  }
  .st-key-isolate_youtube_search_open_btn button p {
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    width: auto !important;
    margin: 0 !important;
    text-align: left !important;
    white-space: normal !important;
    font-size: 0.9375rem !important;
    font-weight: 500 !important;
    letter-spacing: -0.01em !important;
    line-height: 1.3 !important;
    color: var(--color-text-primary, #F5F5F7) !important;
  }
  .st-key-isolate_youtube_search_open_btn button p::after {
    content: "Find a public video by song or artist";
    display: block;
    margin-top: 0.1rem;
    font-size: 0.78rem;
    font-weight: 400;
    line-height: 1.3;
    color: var(--color-text-muted, #98989D);
  }
  .st-key-isolate_source_entry [data-testid="stFileUploader"],
  .st-key-isolate_source_entry [data-testid="stFileUploaderDropzone"],
  .st-key-isolate_source_entry .st-key-isolate_youtube_search_open_btn,
  .st-key-isolate_source_entry .st-key-isolate_youtube_search_open_btn button {
    width: 100% !important;
    margin-left: 0 !important;
    margin-right: 0 !important;
  }
  .st-key-isolate_source_entry [data-testid="stCaptionContainer"] {
    width: 100% !important;
    text-align: center !important;
  }
  .st-key-isolate_source_entry .st-key-isolate_setup_continue {
    display: flex !important;
    justify-content: center !important;
    width: 100% !important;
  }
  .st-key-isolate_source_entry .st-key-isolate_setup_continue button,
  .st-key-isolate_source_entry button.st-key-isolate_setup_continue {
    width: auto !important;
    margin-left: 0 !important;
    margin-right: 0 !important;
  }

  /* Isolation search 3x3. Every card row has a fixed height (16:9 thumbnail,
     2-line title, 1-line meta), so Use / Separate line up across a row however
     long each title is. */
  [data-testid="stDialog"] [data-testid="stHorizontalBlock"]:has([class*="st-key-isolate_youtube_pick_"]) {
    align-items: stretch !important;
  }
  [data-testid="stDialog"] [class*="st-key-isolate_youtube_hit_"] img {
    aspect-ratio: 16 / 9;
    object-fit: cover;
  }
  /* Search thumbnails take a few seconds; hold their 16:9 box in a faint tint so
     results do not sit blank and then jump when the pictures arrive. */
  [data-testid="stDialog"] [data-testid="stImage"] img {
    aspect-ratio: 16 / 9;
    object-fit: cover;
    background-color: color-mix(in srgb, currentColor 10%, transparent);
  }
  [data-testid="stDialog"] [class*="st-key-isolate_youtube_hit_"] [data-testid="stMarkdown"]:not(:has([data-testid="stCaptionContainer"])) p {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    overflow: hidden;
    line-height: 1.5;
    min-height: 3em;
    margin: 0;
  }
  [data-testid="stDialog"] [class*="st-key-isolate_youtube_hit_"] [data-testid="stCaptionContainer"],
  [data-testid="stDialog"] [class*="st-key-isolate_youtube_hit_"] [data-testid="stCaptionContainer"] p {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-height: 1.45em;
  }
  /* Result links read at caption size but full amber: a real caption is drawn
     at 60% opacity, which turns amber brown over navy. */
  [data-testid="stDialog"] [data-testid="stMarkdownContainer"] a[href*="youtube.com"],
  [data-testid="stDialog"] [data-testid="stMarkdownContainer"] a[href*="youtu.be"] {
    font-size: 0.875rem;
  }
  /* A thumbnail has no use for a fullscreen toolbar, and its hover button
     lingered as a stray dot above the grid. */
  [data-testid="stDialog"] [data-testid="stElementToolbar"] {
    display: none !important;
  }
  [data-testid="stDialog"] [class*="st-key-isolate_youtube_pick_"] button,
  [data-testid="stDialog"] [class*="st-key-isolate_youtube_separate_"] button {
    width: 100% !important;
  }

  /* Isolate Queue: non-modal floating activity panel (not a sidebar / drawer). */
  .st-key-isolate_queue_float,
  div[class*="st-key-isolate_queue_float"],
  [data-testid="stElementContainer"]:has(> .st-key-isolate_queue_float):not(:has(.st-key-isolate_queue_toggle_slot)),
  [data-testid="stVerticalBlockBorderWrapper"]:has(> .st-key-isolate_queue_float):not(:has(.st-key-isolate_queue_toggle_slot)) {
    position: fixed !important;
    right: 1.15rem;
    bottom: 1.15rem;
    width: 420px;
    max-width: calc(100vw - 2.3rem);
    max-height: 55vh;
    overflow-x: hidden !important;
    overflow-y: auto !important;
    z-index: 95 !important;
    background: color-mix(in srgb, var(--color-bg-raised, #262629) 92%, transparent) !important;
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.09)) !important;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.44);
    border-radius: 12px;
  }
  .st-key-isolate_queue_float [data-testid="stHorizontalBlock"] {
    flex-wrap: wrap !important;
    gap: 0.35rem !important;
    align-items: stretch !important;
    justify-content: flex-start !important;
  }
  .st-key-isolate_queue_float [class*="st-key-queue_confirm_row"] [data-testid="stHorizontalBlock"] > div {
    flex: 1 1 0 !important;
    width: auto !important;
    min-width: 0 !important;
    max-width: 100% !important;
  }
  .st-key-isolate_queue_float [class*="st-key-queue_confirm_row"] [data-testid="stButton"] button {
    width: 100% !important;
  }
  .st-key-isolate_queue_float [data-testid="stButton"] button p {
    white-space: normal !important;
  }

  /* New-tab outcome/stem tiles: icon stacked above label (same for presets + custom) */
  [class*="st-key-isolate_outcome_pick_"] button,
  [class*="st-key-isolate_stem_pick_"] button {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    gap: 0.35rem !important;
  }
  [class*="st-key-isolate_outcome_pick_"] button {
    white-space: pre-line !important;
    min-height: 7rem !important;
    line-height: 1.35 !important;
    padding: 0.75rem 0.85rem !important;
    overflow-wrap: normal !important;
    word-break: normal !important;
  }
  [class*="st-key-isolate_outcome_pick_"] button p,
  [class*="st-key-isolate_stem_pick_"] button p {
    white-space: pre-line !important;
    text-align: center !important;
    width: 100%;
    overflow-wrap: normal !important;
    word-break: normal !important;
  }
  [class*="st-key-isolate_stem_pick_"] button {
    min-height: 4.1rem !important;
    padding: 0.55rem 0.45rem !important;
  }
  /* Override Streamlit’s “image ≈ font height” cap; keep icon above text */
  [class*="st-key-isolate_outcome_pick_"] button img,
  [class*="st-key-isolate_stem_pick_"] button img,
  [class*="st-key-isolate_outcome_pick_"] button p img,
  [class*="st-key-isolate_stem_pick_"] button p img,
  [class*="st-key-isolate_outcome_pick_"] button span img,
  [class*="st-key-isolate_stem_pick_"] button span img {
    width: 1.9rem !important;
    height: 1.9rem !important;
    max-width: none !important;
    max-height: none !important;
    vertical-align: middle !important;
    flex-shrink: 0;
    object-fit: contain;
    display: block !important;
    margin-left: auto !important;
    margin-right: auto !important;
    margin-top: 0 !important;
    margin-bottom: 0.15rem !important;
  }
  [class*="st-key-isolate_outcome_pick_"] button img,
  [class*="st-key-isolate_outcome_pick_"] button p img,
  [class*="st-key-isolate_outcome_pick_"] button span img {
    width: 2.35rem !important;
    height: 2.35rem !important;
    margin-bottom: 0.25rem !important;
  }

  /* Tighter Isolate/Tab page type: fewer stacked captions */
  section.main h1 {
    padding-top: 0.25rem;
    margin-bottom: 0.45rem;
  }
  section.main [data-testid="stCaptionContainer"] {
    margin-top: 0.15rem;
    margin-bottom: 0.15rem;
  }
  /* New / Mixer / Queue: sleek Apple-style tabs */
  section.main [data-testid="stTabs"] {
    gap: 0.25rem;
  }
  section.main [data-testid="stTabs"] button {
    font-weight: 500 !important;
    font-size: 0.9rem !important;
    line-height: 1.3 !important;
    min-height: 36px !important;
    padding: 0.45rem 0.95rem !important;
    border-radius: 8px !important;
    color: var(--color-text-secondary, inherit) !important;
    background: transparent !important;
    border: 1px solid transparent !important;
    margin: 0.1rem 0 !important;
  }
  section.main [data-testid="stTabs"] button:hover {
    color: var(--color-text-primary, inherit) !important;
    background: var(--color-bg-raised, transparent) !important;
  }
  section.main [data-testid="stTabs"] button[aria-selected="true"] {
    color: #141416 !important;
    font-weight: 600 !important;
    background: var(--color-accent-primary, #f6ad49) !important;
    border-color: var(--color-accent-primary, #f6ad49) !important;
    box-shadow: 0 0 0 1px var(--color-accent-primary, #f6ad49) inset;
  }
  section.main [data-testid="stTabs"] [data-baseweb="tab-highlight"],
  section.main [data-testid="stTabs"] [data-baseweb="tab-border"] {
    height: 3px !important;
    opacity: 0;
  }
</style>
<script>
(function () {
  if (window.__attSidebarSelectGuard) return;
  window.__attSidebarSelectGuard = true;
  function clearSidebarSelection() {
    var sel = window.getSelection && window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return;
    var node = sel.anchorNode;
    var el = node && (node.nodeType === 1 ? node : node.parentElement);
    if (el && el.closest && el.closest('[data-testid="stSidebar"]')) {
      sel.removeAllRanges();
    }
  }
  document.addEventListener("selectionchange", clearSidebarSelection);
  document.addEventListener("mouseup", clearSidebarSelection);
})();
(function () {
  /* A press inside an iframe never reaches this page, so an open popover stayed
     over the mixer and over the next song. */
  if (window.__attPopoverIframeClose) return;
  window.__attPopoverIframeClose = true;
  window.addEventListener("blur", function () {
    setTimeout(function () {
      var active = document.activeElement;
      if (!active || active.tagName !== "IFRAME") return;
      if (!document.querySelector('[data-testid="stPopoverBody"]')) return;
      if (active.closest('[data-testid="stPopoverBody"]')) return;
      document.body.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
      document.body.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    }, 0);
  });
})();
(function () {
  /* Streamlit sets iframe title to the component path (e.g. ui.home_component
     .audio_tools_home). That reads as a debug tooltip over Home; clear it. */
  if (window.__attClearHomeIframeTitle) return;
  window.__attClearHomeIframeTitle = true;
  function clearHomeTitles() {
    if (!document.querySelector(".att-home-v2")) return;
    var frames = document.querySelectorAll(
      'iframe[title*="audio_tools_home"], iframe[title*="home_component"]'
    );
    for (var i = 0; i < frames.length; i++) {
      if (frames[i].getAttribute("title")) frames[i].removeAttribute("title");
    }
  }
  clearHomeTitles();
  new MutationObserver(clearHomeTitles).observe(document.documentElement, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ["title"],
  });
})();
</script>
<script>
(function () {
  function svgOk(diagram) {
    var trimmed = String(diagram || "").trim();
    var open = "<" + "svg";
    var close = "<" + "/svg" + ">";
    if (trimmed.slice(0, open.length) !== open || trimmed.slice(-close.length) !== close) return false;
    var lower = trimmed.toLowerCase();
    if (lower.indexOf("script") !== -1) return false;
    if (lower.indexOf("foreignobject") !== -1) return false;
    if (/\\son[a-z]+\\s*=/.test(lower)) return false;
    return true;
  }
  function paintChord(data) {
    if (!data || typeof data !== "object" || data.source !== "att-sidebar-chord") return;
    if (typeof data.symbol !== "string" || data.symbol.length < 1 || data.symbol.length > 40) return;
    if (data.symbol === "—") return;
    var root = document.querySelector(".att-sidebar-chord");
    if (!root) return;
    var symbolEl = root.querySelector(".att-sidebar-chord-symbol");
    var diagramEl = root.querySelector(".att-sidebar-chord-diagram");
    if (symbolEl && symbolEl.textContent !== data.symbol) symbolEl.textContent = data.symbol;
    if (
      diagramEl &&
      typeof data.diagram === "string" &&
      svgOk(data.diagram) &&
      diagramEl.getAttribute("data-diagram") !== data.diagram
    ) {
      diagramEl.setAttribute("data-diagram", data.diagram);
      diagramEl.innerHTML = data.diagram;
    }
  }
  if (!window.__attSidebarChord) {
    window.__attSidebarChord = function (event) {
      if (!event || event.source === window) return;
      paintChord(event.data);
    };
    window.addEventListener("message", window.__attSidebarChord);
    window.setInterval(function () {
      if (!document.querySelector(".att-sidebar-chord")) return;
      var raw = null;
      try {
        raw = localStorage.getItem("att-sidebar-chord");
      } catch (err) {
        return;
      }
      if (!raw) return;
      try {
        paintChord(JSON.parse(raw));
      } catch (err) {
        /* ignore a bad stored chord */
      }
    }, 200);
  }
})();
</script>
""",
    unsafe_allow_javascript=True,
)

# Full-page loading overlay for one-shot cross-page nav only. Decided here before
# pg.run() so the swap paints immediately. Uses a self-contained overlay root (not
# .stApp::before) so idle runs can unmount/clear it — in-memory worker flags
# alone used to leave the overlay stuck on Mixer after success. Running jobs are
# NOT an input: the app stays usable during separation, so the status strip on the
# isolate page owns that state instead of a window-wide scrim.
def _loading_overlay_html(label: str) -> str:
    safe = (
        label.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
    return f"""
<style>
  @keyframes audiotools-circle-spin {{
    from {{ transform: rotate(0deg); }}
    to {{ transform: rotate(360deg); }}
  }}
  @keyframes audiotools-arm {{
    from {{ pointer-events: none; }}
    to {{ pointer-events: auto; }}
  }}
  .audiotools-global-loading-root {{
    position: fixed;
    inset: 0;
    z-index: 9990;
    pointer-events: none;
    display: flex;
    align-items: center;
    justify-content: center;
    animation: audiotools-arm 0.4s step-end forwards;
  }}
  .audiotools-global-loading-root .audiotools-dim {{
    position: absolute;
    inset: 0;
    background: rgba(0, 0, 0, 0.28);
    opacity: 0;
    animation: audiotools-dim-in 0.18s cubic-bezier(0.22, 1, 0.36, 1) both;
    animation-delay: 0.4s;
  }}
  .audiotools-global-loading-root .audiotools-global-loading {{
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.7rem;
    opacity: 0;
    animation: audiotools-dim-in 0.18s cubic-bezier(0.22, 1, 0.36, 1) both;
    animation-delay: 0.4s;
  }}
  .audiotools-global-loading-root .audiotools-spinner {{
    width: 28px;
    height: 28px;
    border-radius: 50%;
    border: 2.5px solid color-mix(in srgb, var(--text-color, #fff) 28%, transparent);
    border-top-color: var(--text-color, rgba(255, 255, 255, 0.95));
    animation: audiotools-circle-spin 0.75s linear infinite;
  }}
  @media (prefers-reduced-motion: reduce) {{
    .audiotools-global-loading-root .audiotools-dim {{
      backdrop-filter: none;
      -webkit-backdrop-filter: none;
    }}
    .audiotools-global-loading-root .audiotools-spinner {{
      animation: none;
    }}
  }}
  .audiotools-global-loading-root .audiotools-loading-label {{
    color: var(--text-color, rgba(255, 255, 255, 0.95));
    font-size: 0.95rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    text-shadow: 0 1px 4px rgba(0, 0, 0, 0.45);
  }}
</style>
<div class="audiotools-global-loading-root" aria-live="polite" aria-busy="true">
  <div class="audiotools-dim" aria-hidden="true"></div>
  <div class="audiotools-global-loading">
    <div class="audiotools-spinner" aria-hidden="true"></div>
    <div class="audiotools-loading-label">{safe}</div>
  </div>
</div>
"""


_LOADING_OVERLAY_CLEAR_HTML = """
<style>
  .audiotools-global-loading-root { display: none !important; }
  .stApp::before, .stApp::after { content: none !important; display: none !important; }
</style>
"""

# Lite/Pro flips a lot of controls in one rerun. st.html strips <script>, so the
# overlay lives in an st.empty() slot that Python clears once pg.run() returns.
_MODE_SWITCH_HTML = """
<style>
  @keyframes audiotools-gear-spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
  html:has(.audiotools-mode-switch) body * {
    pointer-events: none !important;
  }
  .audiotools-mode-switch {
    position: fixed;
    inset: 0;
    z-index: 2147483646;
    display: flex !important;
    align-items: center;
    justify-content: center;
    background: rgba(0, 0, 0, 0.28);
    pointer-events: auto !important;
    cursor: wait;
    animation: audiotools-dim-in 0.16s cubic-bezier(0.22, 1, 0.36, 1) both;
    /* Clicks are blocked at once; the scrim shows only for a slow switch. */
    animation-delay: 0.3s;
  }
  html:has(.audiotools-mode-switch) body .audiotools-mode-switch,
  html:has(.audiotools-mode-switch) body .audiotools-mode-switch * {
    pointer-events: auto !important;
    cursor: wait;
  }
  .audiotools-mode-switch-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.7rem;
    padding: 1.15rem 1.4rem 1rem;
    border-radius: 14px;
    position: relative;
    background: var(--color-bg-raised, #262629);
    border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.12));
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.42);
  }
  .audiotools-gear {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    border: 2.5px solid color-mix(in srgb, var(--color-accent-primary, #f6ad49) 28%, transparent);
    border-top-color: var(--color-accent-primary, #f6ad49);
    animation: audiotools-gear-spin 0.75s linear infinite;
  }
  @media (prefers-reduced-motion: reduce) {
    .audiotools-mode-switch {
      /* No fade, same wait: an instant scrim would flash on every quick switch. */
      animation: audiotools-dim-in 0.01s steps(1) 0.3s both;
    }
    .audiotools-gear {
      animation: none;
    }
  }
  .audiotools-mode-switch-label {
    color: #ffffff;
    font-size: 0.95rem;
    font-weight: 600;
    letter-spacing: 0.01em;
    white-space: nowrap;
  }
</style>
<div class="audiotools-mode-switch" role="status" aria-live="polite" aria-busy="true">
  <div class="audiotools-mode-switch-card">
    <div class="audiotools-gear" aria-hidden="true"></div>
    <div class="audiotools-mode-switch-label">Switching…</div>
  </div>
</div>
"""

_nav_requested = bool(st.session_state.pop("_nav_loading", False))
_nav_overlay_slot = st.empty()
if should_show_global_loading(nav_requested=_nav_requested):
    _nav_overlay_slot.html(_loading_overlay_html("Loading…"))
else:
    _nav_overlay_slot.html(_LOADING_OVERLAY_CLEAR_HTML)

# Load and inject theme (must be before pg.run so iframe components get correct vars)
load_theme_state(st.session_state)
if apply_native_theme(st.session_state):
    st.rerun()
theme_css = build_theme_css_vars(st.session_state)
st.html(f"<style>{theme_css}</style>")
from ui.design_tokens import home_flag_css, lockup_html, ui_v2_enabled

if ui_v2_enabled():
    st.html('<div class="att-shell-v2" hidden></div>')
    st.html("<style>" + home_flag_css(get_effective_theme_mode(st.session_state)) + "</style>")
    with st.sidebar:
        st.html(lockup_html())

_ui_state_path = DATA_DIR / ISOLATE_UI_STATE_FILENAME


def _persist_mode() -> None:
    st.session_state["_ui_mode_switching"] = True
    write_ui_mode(_ui_state_path, st.session_state.get(UI_MODE_KEY))


def _persist_debug_mode() -> None:
    write_debug_telemetry_mode(_ui_state_path, bool(st.session_state.get(DEBUG_TELEMETRY_UI_KEY)))


_pages = Path(__file__).parent / "pages"
_nav = [
    st.Page(str(_pages / "home.py"), title="Home", default=True),
    st.Page(str(_pages / "isolate.py"), title="Audio Isolation"),
    st.Page(str(_pages / "youtube_audio.py"), title="YouTube to MP3"),
    # Left out of the sidebar until its tabs can be trusted; it still opens by address.
    st.Page(str(_pages / "tab_pdf.py"), title="Tab PDF (demo)", visibility="hidden"),
    st.Page(str(_pages / "settings.py"), title="Settings"),
]
# Before any widget: until pages are declared, Streamlit files widgets under the
# page rather than the app, and the Lite/Pro choice was lost on the first page change.
pg = st.navigation(_nav)

# Lite auto-profiles speed/device/guitar from RAM/GPU; Pro exposes every control.
# Same shared engine either way. Seeded from disk before the radio instantiates
# so a returning user keeps their Lite/Pro choice.
load_ui_mode(st.session_state, _ui_state_path)
st.sidebar.radio(
    "Interface",
    options=list(UI_MODES),
    key=UI_MODE_KEY,
    horizontal=True,
    on_change=_persist_mode,
    help=(
        "Lite picks speed and device for this computer and shows what it detected. "
        "Pro adds engine, performance and diagnostic controls. Switching is safe "
        "and keeps your current work."
    ),
)
load_debug_telemetry_mode(st.session_state, _ui_state_path)
st.sidebar.toggle(
    "Debug mode",
    key=DEBUG_TELEMETRY_UI_KEY,
    on_change=_persist_debug_mode,
    help=(
        "Capture every pipeline step, logs, jobs, and split diagnostics into a "
        "downloadable Debug Pack (.zip) for troubleshooting or sharing with an agent."
    ),
)
_dbg_slot = (
    st.sidebar.container(key="sidebar_debug_drawer")
    if bool(st.session_state.get(DEBUG_TELEMETRY_UI_KEY))
    else None
)
st.session_state.pop("_sidebar_debug_slot", None)
st.sidebar.caption(_DEMO_BLURB)
start_daily_check()
if _newer := available_update():
    st.sidebar.link_button(f"Get version {_newer}", RELEASES_URL, width="stretch")


def _streamlit_page_name() -> str:
    try:
        url = str(st.context.url or "")
    except Exception:
        return ""
    path = urlparse(url).path.rstrip("/")
    if not path:
        return ""
    return path.rsplit("/", 1)[-1]


def _publish_analysis_foreground() -> None:
    """Tell the background worker which song is open in the mixer."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    active = None
    if _streamlit_page_name() == "isolate":
        shell = st.session_state.get(SHELL_VIEW_KEY)
        viewing = st.session_state.get("isolate_viewing_run_dir")
        if shell == "mix" and isinstance(viewing, str) and viewing.strip():
            active = viewing
    try:
        from ui.isolate_jobs import write_analysis_foreground

        write_analysis_foreground(active)
    except Exception:
        logger.debug("Could not record the open mix for background analysis", exc_info=True)


ANALYSIS_POLL_ACTIVE_SECONDS = 2.0
# Only while a job is in flight or analysis is pending: the worker can hand off
# to analysis without a rerun here. Fully idle mounts no timer at all.
ANALYSIS_POLL_IDLE_SECONDS = 6.0


def _analysis_status_body() -> None:
    """Live key-and-chord progress. A Home refresh is the only full rerun.

    The notice sits in a fixed overlay slot (app CSS), never in page flow,
    so it cannot push the title down when it appears (I-628).
    """
    from ui.isolate_jobs import read_background_analysis_status
    from ui.pages.home import (
        analysis_status_markup,
        analysis_status_notice,
        analysis_status_should_refresh_page,
        analysis_status_token,
    )

    status = read_background_analysis_status()
    notice = analysis_status_notice(status)
    if notice:
        with st.container(key="att_analysis_status_slot"):
            st.html(analysis_status_markup(notice))
    token = analysis_status_token(status)
    previous = st.session_state.get("_analysis_status_token")
    st.session_state["_analysis_status_token"] = token
    # A whole-page run is drawing this status already, and may be carrying a click:
    # restarting it before Home is drawn made Streamlit drop that click.
    if st.session_state.pop("_analysis_status_page_run", False):
        return
    if analysis_status_should_refresh_page(_streamlit_page_name(), token, previous if isinstance(previous, str) else None):
        st.rerun()


def _mount_analysis_status() -> None:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    import multiprocessing

    if multiprocessing.parent_process() is not None:
        return
    from ui.isolate_jobs import jobs_active, read_background_analysis_status
    from ui.pages.home import analysis_poll_interval

    interval = analysis_poll_interval(
        read_background_analysis_status(),
        jobs_running=jobs_active(),
        active_seconds=ANALYSIS_POLL_ACTIVE_SECONDS,
        idle_seconds=ANALYSIS_POLL_IDLE_SECONDS,
    )
    st.session_state["_analysis_status_page_run"] = True
    st.fragment(_analysis_status_body, run_every=interval)()


_mount_analysis_status()


def _start_background_analysis() -> None:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    try:
        from ui.isolate_jobs import start_background_analysis

        start_background_analysis()
    except Exception:
        logger.debug("Background analysis did not start", exc_info=True)


def _render_global_sidebar_debug_drawer(
    slot: Any,
    *,
    page_name: str,
    page_error_tb: str | None = None,
) -> None:
    """Universal sidebar Debug Pack exporter available on every page."""
    from audio_to_tab.debug_telemetry import (
        compute_quick_split_autopsy,
        export_run_debug_bundle,
    )
    from ui.common import list_recent_runs
    from ui.desktop_export import (
        default_export_dir,
        export_song_dir,
        open_path_in_os,
        sanitize_export_name,
    )
    scope_labels = {"general": "General", "lead_rhythm": "Lead / Rhythm"}
    if st.session_state.get("debug_pack_scope") not in scope_labels:
        st.session_state["debug_pack_scope"] = "general"

    active_run = str(st.session_state.get("isolate_run_dir") or "").strip()
    active_title = str(st.session_state.get("isolate_base_name") or "").strip()
    runs = sorted(
        [
            *list_recent_runs("isolate", limit=10),
            *list_recent_runs("tab_pdf", limit=5),
        ],
        key=lambda r: float(r.get("created_at") or 0.0),
        reverse=True,
    )[:10]
    target_choices: list[tuple[str, str | None, str]] = []
    if active_run and Path(active_run).is_dir():
        target_choices.append(
            (f"auto_active", active_run, f"Current: {(active_title or Path(active_run).name)[:24]}")
        )
    elif runs:
        newest_dir = str(runs[0].get("run_dir") or "")
        newest_title = str(runs[0].get("title") or Path(newest_dir).name)
        target_choices.append(("auto_latest", newest_dir, f"Latest: {newest_title[:24]}"))
    for idx, row in enumerate(runs):
        rdir = str(row.get("run_dir") or "")
        if not rdir or any(c[1] == rdir for c in target_choices):
            continue
        rtitle = str(row.get("title") or Path(rdir).name)
        target_choices.append((f"run_{idx}", rdir, rtitle[:28]))
    target_choices.append(("session_only", None, "Session / jobs & logs only"))

    choice_map = {cid: (rdir, label) for cid, rdir, label in target_choices}
    ids = [cid for cid, _, _ in target_choices]

    with slot:
        st.caption("Debug pack")
        scope = st.segmented_control(
            "Scope",
            options=list(scope_labels),
            format_func=lambda k: scope_labels[k],
            key="debug_pack_scope",
            label_visibility="collapsed",
        )
        scope = scope if scope in scope_labels else "general"

        picked_id = st.selectbox(
            "Target",
            options=ids,
            format_func=lambda cid: choice_map[cid][1],
            key="debug_pack_target_id",
            label_visibility="collapsed",
        )
        selected_run_str, selected_label = choice_map.get(picked_id, (None, "Session"))
        selected_run = Path(selected_run_str) if selected_run_str and Path(selected_run_str).is_dir() else None
        base_name = (
            active_title
            if (selected_run and active_run and str(selected_run) == active_run and active_title)
            else (
                next((str(r.get("title") or "") for r in runs if str(r.get("run_dir") or "") == str(selected_run)), "")
                or (selected_run.name if selected_run else "audio_tools_session")
            )
        )

        if page_error_tb:
            st.caption("This page error will be included in the pack.")
        elif selected_run is not None:
            aut = compute_quick_split_autopsy(selected_run)
            diag = aut.get("diagnostics_summary") or {}
            if scope == "lead_rhythm":
                bits = [
                    str(diag.get("method") or "none"),
                    str(diag.get("reason_code") or diag.get("outcome") or "n/a"),
                    f"corr {aut.get('guitar_corr_lr', 'n/a')}",
                ]
                if aut.get("has_split"):
                    l_pct = float(aut.get("lead_energy_share") or 0.0) * 100.0
                    r_pct = float(aut.get("rhythm_energy_share") or 0.0) * 100.0
                    bits.append(f"Lead {l_pct:.0f}% / Rhythm {r_pct:.0f}%")
                flags = aut.get("anomaly_flags") or []
                if flags:
                    bits.append(f"{len(flags)} flag(s)")
                st.caption(" · ".join(bits))
            else:
                st.caption(
                    f"{diag.get('reason_code') or 'no split file'} · "
                    f"corr {aut.get('guitar_corr_lr', 'n/a')}"
                )

        user_note = st.text_area(
            "What went wrong?",
            key="debug_agent_user_note",
            height=68,
            placeholder="Optional note for the pack.",
        )

        if st.button(
            "Download Debug Pack",
            key="debug_sidebar_export_pack",
            type="primary",
            width="stretch",
        ):
            try:
                raw_export_dir = st.session_state.get("isolate_export_dir")
                export_root = (
                    Path(str(raw_export_dir)).expanduser()
                    if raw_export_dir
                    else default_export_dir()
                )
                dest_dir = export_song_dir(export_root, str(base_name))
                is_active = bool(selected_run and active_run and str(selected_run) == active_run)
                with st.spinner("Packing debug pack…"):
                    res = export_run_debug_bundle(
                        selected_run,
                        export_dir=dest_dir,
                        data_dir=DATA_DIR,
                        base_name=str(base_name),
                        artifacts=st.session_state.get("isolate_artifacts") if is_active else None,
                        live_mixer_state=(
                            dict(st.session_state.get("isolate_mixer_state") or {})
                            if is_active
                            else None
                        ),
                        ui_session_summary={
                            "active_page": page_name or "home",
                            "ui_mode": st.session_state.get(UI_MODE_KEY),
                            "target_label": selected_label,
                        },
                        tester_note=str(user_note or ""),
                        focus_timestamp="",
                        include_audio_probes=True,
                        use_basic_pitch=(scope == "lead_rhythm"),
                        scope=scope,
                        page_error_tb=page_error_tb,
                    )
                exported = Path(str(res.get("exported_path") or res.get("bundle_path")))
                open_path_in_os(exported.parent)
                st.session_state["debug_last_pack_path"] = str(exported)
                st.session_state["debug_last_pack_name"] = exported.name
                st.rerun()
            except Exception as exc:
                st.error(f"Debug Pack failed: {exc}")

        if saved_path := st.session_state.get("debug_last_pack_path"):
            p = Path(str(saved_path))
            st.caption(f"Saved {p.name}")
            if p.is_file():
                st.download_button(
                    "Save a copy",
                    data=p.read_bytes(),
                    file_name=sanitize_export_name(p.stem) + ".zip",
                    mime="application/zip",
                    key="debug_sidebar_browser_dl",
                    width="stretch",
                )


_start_background_analysis()
_mode_switching = bool(st.session_state.pop("_ui_mode_switching", False))
_mode_switch_slot = st.empty()
if _mode_switching:
    _mode_switch_slot.html(_MODE_SWITCH_HTML)
_page_error_tb: str | None = None
try:
    pg.run()
except Exception:
    # The last resort. Without it the page becomes a Python traceback.
    _page_error_tb = traceback.format_exc()
    logger.exception("A page failed to draw")
    with st.container(key="att_page_error"):
        st.error("Something went wrong on this page. Your saved songs are not affected.")
        if st.button("Try again", key="att_page_retry", type="primary"):
            st.rerun()
        with st.expander("Details for a bug report"):
            st.code(_page_error_tb, language=None)
finally:
    _publish_analysis_foreground()
    if _nav_requested:
        _nav_overlay_slot.empty()
    if _mode_switching:
        _mode_switch_slot.empty()
if bool(st.session_state.get(DEBUG_TELEMETRY_UI_KEY)) and _dbg_slot is not None:
    _render_global_sidebar_debug_drawer(
        _dbg_slot,
        page_name=_streamlit_page_name(),
        page_error_tb=_page_error_tb,
    )
