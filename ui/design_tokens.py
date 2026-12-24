"""Desktop shell tokens for AUDIO_TOOLS_UI_V2.

Apple Studio Dark neutral scale (#1C1C1E ground, #161618 sidebar, #262629
raised surfaces, #F6AD49 surgical amber signal). Do not import this from the
mixer. Do not copy these values into theme presets.
"""

from __future__ import annotations

import base64
import os
import re
from pathlib import Path

# Apple Studio Dark neutral hierarchy + surgical amber signal.
HOME_BG = "#1C1C1E"
HOME_SIDEBAR = "#161618"
HOME_CARD = "#262629"
# One step lighter so hover and active neutral segments read crisply.
HOME_CARD_HOVER = "#323236"
HOME_WASH = HOME_CARD
HOME_WASH_HOVER = HOME_CARD_HOVER
HOME_TEXT = "#F5F5F7"
HOME_TEXT_SECONDARY = "#C7C7CC"
# 12px ages & metadata. 5.91:1 on #1C1C1E.
HOME_TEXT_META = "#98989D"
# Interface label. 5.91:1 on #1C1C1E.
HOME_TEXT_MUTED = "#98989D"
HOME_CHIP = "#98989D"
HOME_ACCENT = "#F6AD49"
HOME_SELECTED = HOME_ACCENT
HOME_ICON_ACCENT = HOME_ACCENT
HOME_ICON = "#C7C7CC"
# Quiet hairline border. Focus uses HOME_ACCENT.
HOME_LINE = "#636366"
HOME_WORDMARK = HOME_TEXT
HOME_ART = "#131315"

HOME_TOKENS: dict[str, str] = {
    "bg": HOME_BG,
    "card": HOME_CARD,
    "wash": HOME_WASH,
    "wash_hover": HOME_WASH_HOVER,
    "text": HOME_TEXT,
    "text_secondary": HOME_TEXT_SECONDARY,
    "text_meta": HOME_TEXT_META,
    "text_muted": HOME_TEXT_MUTED,
    "chip": HOME_CHIP,
    "selected": HOME_SELECTED,
    "icon_accent": HOME_ICON_ACCENT,
    "icon": HOME_ICON,
    "line": HOME_LINE,
    "accent": HOME_ACCENT,
    "wordmark": HOME_WORDMARK,
}


def ui_v2_enabled() -> bool:
    """The clean Home is the default. Set AUDIO_TOOLS_UI_V2=0 to keep the old page."""
    raw = os.environ.get("AUDIO_TOOLS_UI_V2", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _channel(value: float) -> float:
    value = value / 255.0
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def _luminance(hex_color: str) -> float:
    raw = hex_color.removeprefix("#")
    red = int(raw[0:2], 16)
    green = int(raw[2:4], 16)
    blue = int(raw[4:6], 16)
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast for two opaque hex colors."""
    lighter = max(_luminance(foreground), _luminance(background))
    darker = min(_luminance(foreground), _luminance(background))
    return (lighter + 0.05) / (darker + 0.05)


def _mask(svg: str) -> str:
    encoded = (
        svg.replace("\n", "")
        .replace('"', "'")
        .replace("#", "%23")
        .replace("<", "%3C")
        .replace(">", "%3E")
    )
    return f"url(\"data:image/svg+xml,{encoded}\")"


# Original filled icons. viewBox 0 0 16 16. Not copied from another product.
_ICON_HOME = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'>"
    "<path fill='%23000' d='M8 1.4 1.2 7.2V14.6h4.4V9.6h4.8v5H14.8V7.2z'/></svg>"
)
_ICON_WAVE = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'>"
    "<path fill='%23000' d='M1 8h2.2V6H1zm3.4-4h2.2V12H4.4zm3.4 2.2h2.2v5.6H7.8zM11.2 2.4H13.4V13.6h-2.2z'/></svg>"
)
_ICON_SAVE = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'>"
    "<path fill='%23000' d='M7 1h2v6.2h2.6L8 11.2 4.4 7.2H7zM2.5 12.2h11V15h-11z'/></svg>"
)
_ICON_GEAR = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'>"
    "<path fill='%23000' fill-rule='evenodd' d='M7.1 0h1.8v2.1h-1.8zM7.1 13.9h1.8V16h-1.8z"
    "M0 7.1h2.1v1.8H0zm13.9 0H16v1.8h-2.1zM8 2.7a5.3 5.3 0 1 0 0 10.6 5.3 5.3 0 0 0 0-10.6z"
    "m0 2.6a2.7 2.7 0 1 1 0 5.4 2.7 2.7 0 0 1 0-5.4z'/></svg>"
)


def lockup_html() -> str:
    """Audio Tools mark. Fixed into the rail by the shell CSS."""
    icon = Path(__file__).resolve().parent / "icon.png"
    image = ""
    if icon.is_file():
        encoded = base64.b64encode(icon.read_bytes()).decode("ascii")
        image = f'<img alt="" src="data:image/png;base64,{encoded}"/>'
    return (
        '<div class="att-home-lockup" role="img" aria-label="Audio Tools">'
        f'<span class="mark">{image}</span><span class="word">Audio Tools</span></div>'
    )


# Light mode: macOS Sequoia neutral light ground with high-contrast dark ink.
_LIGHT_INK = "#1D1D1F"
_LIGHT_INK_SECONDARY = "#3A3A3C"
_LIGHT_INK_SOFT = "#636366"
_LIGHT_GROUND = "#F5F5F7"
_LIGHT_SIDEBAR = "#ECECEE"
_LIGHT_LIFT = "#E5E5EA"
_SHELL_LIGHT: dict[str, str] = {
    HOME_BG: _LIGHT_GROUND,
    HOME_SIDEBAR: _LIGHT_SIDEBAR,
    HOME_CARD: "#FFFFFF",
    HOME_CARD_HOVER: _LIGHT_LIFT,
    HOME_TEXT: _LIGHT_INK,
    HOME_TEXT_META: _LIGHT_INK_SOFT,
    HOME_TEXT_MUTED: _LIGHT_INK_SOFT,
    HOME_ART: "#E8E8ED",
}
_HOME_LIGHT_VARS: dict[str, str] = {
    "--home-bg": _LIGHT_GROUND,
    "--home-card": "#FFFFFF",
    "--home-wash": "#FFFFFF",
    "--home-wash-hover": _LIGHT_LIFT,
    "--home-inset": "#E8E8ED",
    "--home-text": _LIGHT_INK,
    "--home-text-secondary": _LIGHT_INK_SECONDARY,
    "--home-text-meta": _LIGHT_INK_SOFT,
    "--home-chip": _LIGHT_INK_SOFT,
    "--home-icon": "#48484A",
    "--home-on-accent": "#141416",
    "--home-line": "rgba(0, 0, 0, 0.12)",
    "--home-art": "#E8E8ED",
    "--home-track": "rgba(0, 0, 0, 0.10)",
    "--home-rule": "rgba(0, 0, 0, 0.08)",
    "color-scheme": "light",
}


def home_theme_vars(mode: str) -> dict[str, str]:
    """Colours the Home iframe swaps in. Its own stylesheet is the dark set."""
    return dict(_HOME_LIGHT_VARS) if mode == "light" else {}


def home_flag_css(mode: str = "dark") -> str:
    """Shell chrome for every page, plus Home-only canvas rules."""
    css = _shell_css()
    if mode != "light":
        return css
    # One pass: chained replaces would collide on shared tokens.
    return re.sub(
        "|".join(map(re.escape, _SHELL_LIGHT)),
        lambda match: _SHELL_LIGHT[match.group()],
        css,
    )


def _shell_css() -> str:
    icons = (
        (1, _ICON_HOME),
        (2, _ICON_WAVE),
        (3, _ICON_SAVE),
        (4, _ICON_GEAR),
    )
    icon_rules = "\n".join(
        "  .stApp:has(.att-shell-v2) [data-testid='stSidebarNav'] li:nth-child("
        f"{index}) a {{ --att-nav-icon: {_mask(svg)}; }}"
        for index, svg in icons
    )
    return f"""
  .stApp:has(.att-home-v2),
  .stApp:has(.att-home-v2) [data-testid="stAppViewContainer"],
  .stApp:has(.att-home-v2) [data-testid="stMain"],
  .stApp:has(.att-home-v2) [data-testid="stMainBlockContainer"] {{
    background: {HOME_BG} !important;
  }}
  /* Full-bleed Home hides the Streamlit header while the rail is open.
     Streamlit 1.59 renders stExpandSidebarButton inside stHeader when the
     sidebar collapses — reveal that header only in the collapsed state. */
  .stApp:has(.att-home-v2) [data-testid="stHeader"] {{
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
  }}
  .stApp:has(.att-home-v2):has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stHeader"] {{
    display: flex !important;
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100% !important;
    height: 48px !important;
    min-height: 0 !important;
    background: transparent !important;
    pointer-events: none !important;
    z-index: 1000 !important;
  }}
  .stApp:has(.att-home-v2):has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stToolbar"] {{
    width: 100% !important;
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
    min-height: 0 !important;
    height: 48px !important;
  }}
  /* ⋮ main menu: top-right of the viewport when the rail is collapsed. */
  .stApp:has(.att-home-v2):has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMainMenu"],
  .stApp:has(.att-home-v2):has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMainMenuButton"] {{
    position: fixed !important;
    top: 12px !important;
    right: 12px !important;
    left: auto !important;
    z-index: 1001 !important;
    pointer-events: auto !important;
    visibility: visible !important;
    opacity: 1 !important;
    color: {HOME_TEXT} !important;
  }}
  .stApp:has(.att-home-v2) [data-testid="stMain"] {{
    height: 100vh !important;
    overflow: hidden !important;
  }}
  /* Collapsed: slim top pocket for >> so it does not cover Home content. */
  .stApp:has(.att-home-v2):has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMain"] {{
    box-sizing: border-box !important;
    padding-top: 48px !important;
    background: {HOME_BG} !important;
  }}
  .stApp:has(.att-home-v2) [data-testid="stMain"] [data-testid="stMainBlockContainer"],
  .stApp:has(.att-home-v2) [data-testid="stMain"] [data-testid="stVerticalBlock"] {{
    height: 100% !important;
    max-width: none !important;
    padding: 0 !important;
    margin: 0 !important;
    gap: 0 !important;
  }}
  .stApp:has(.att-home-v2) [data-testid="stElementContainer"]:has([data-testid="stHtml"]) {{
    height: 0 !important;
    min-height: 0 !important;
    flex: 0 0 0px !important;
    overflow: hidden !important;
    padding: 0 !important;
    margin: 0 !important;
  }}
  .stApp:has(.att-home-v2) [data-testid="stElementContainer"]:has([data-testid="stCustomComponentV1"]),
  .stApp:has(.att-home-v2) [data-testid="stElementContainer"]:has(iframe) > div,
  .stApp:has(.att-home-v2) [data-testid="stCustomComponentV1"] {{
    height: 100% !important;
    min-height: 0 !important;
    flex: 1 1 auto !important;
    max-width: none !important;
    padding: 0 !important;
    margin: 0 !important;
  }}
  .stApp:has(.att-home-v2) [data-testid="stMain"] .block-container {{
    max-width: none !important;
    padding: 0 !important;
  }}
  .stApp:has(.att-home-v2) iframe {{
    display: block !important;
    width: 100% !important;
    height: 100% !important;
    min-height: 0 !important;
    border: 0 !important;
  }}
  [data-testid="stElementContainer"]:has(.att-shell-v2) {{
    height: 0 !important;
    min-height: 0 !important;
    flex: 0 0 0px !important;
    overflow: hidden !important;
    padding: 0 !important;
    margin: 0 !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] {{
    position: relative !important;
    width: 240px !important;
    min-width: 240px !important;
    max-width: 240px !important;
    background: {HOME_SIDEBAR} !important;
    color: {HOME_TEXT} !important;
    border-right: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.08)) !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"][aria-expanded="false"] {{
    width: 0 !important;
    min-width: 0 !important;
    max-width: 0 !important;
    overflow: visible !important;
    border-right: 0 !important;
  }}
  .att-home-lockup {{
    position: fixed;
    top: 24px;
    left: 20px;
    width: auto;
    height: 28px;
    display: flex;
    align-items: center;
    gap: 9px;
    overflow: hidden;
    z-index: 6;
    color: {HOME_WORDMARK};
    text-decoration: none;
  }}
  .att-home-lockup .mark {{
    width: 26px;
    height: 26px;
    border-radius: 6px;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 26px;
  }}
  .att-home-lockup img {{
    width: 26px;
    height: 26px;
    display: block;
    border-radius: 6px;
  }}
  .att-home-lockup .word {{
    font-size: 13.5px;
    line-height: 20px;
    font-weight: 500;
    letter-spacing: -0.01em;
    color: {HOME_WORDMARK};
    white-space: nowrap;
  }}
  /* Expanded rail: collapse chevron sits at the right edge of the 240px rail. */
  .stApp:has(.att-shell-v2) [data-testid="stSidebarCollapseButton"] {{
    position: absolute !important;
    top: 30px !important;
    left: 196px !important;
    width: 24px !important;
    height: 24px !important;
    z-index: 7 !important;
    visibility: visible !important;
  }}
  /* Collapsed reopen lives in stHeader (Streamlit 1.59). Sit it in the
     48px top pocket above Home content — not over the library surface. */
  .stApp:has(.att-shell-v2) [data-testid="stExpandSidebarButton"] {{
    position: fixed !important;
    top: 12px !important;
    left: 12px !important;
    width: 24px !important;
    height: 24px !important;
    min-height: 24px !important;
    padding: 0 !important;
    z-index: 1001 !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
    background: transparent !important;
    color: {HOME_TEXT} !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarCollapseButton"] button {{
    width: 24px !important;
    height: 24px !important;
    min-height: 24px !important;
    padding: 0 !important;
    background: transparent !important;
    color: {HOME_TEXT} !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
  .stApp:has(.att-shell-v2) [data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {{
    font-size: 16px !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarContent"] {{
    padding-left: 0 !important;
    padding-right: 0 !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stElementContainer"]:has(.att-home-lockup) {{
    height: 0 !important;
    min-height: 0 !important;
    flex: 0 0 0px !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarUserContent"] {{
    width: 100% !important;
    box-sizing: border-box !important;
    padding: 8px 12px 16px !important;
    margin: 0 !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarUserContent"] [data-testid="stElementContainer"] {{
    width: 100% !important;
    margin-left: 0 !important;
    margin-right: 0 !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarHeader"] {{
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] {{
    padding-top: 66px !important;
    margin-top: 0 !important;
  }}
  .stApp:has([data-testid="stSidebar"][aria-expanded="false"]) .att-home-lockup {{
    display: none !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a {{
    width: 216px !important;
    height: 32px !important;
    min-height: 32px !important;
    margin: 1px 0 1px 12px !important;
    padding: 6px 10px !important;
    border-radius: 7px !important;
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
    box-sizing: border-box !important;
    font-size: 13px !important;
    line-height: 18px !important;
    font-weight: 400 !important;
    color: {HOME_TEXT} !important;
    background: transparent !important;
    transition: background-color 120ms ease, color 120ms ease !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a span {{
    display: inline-flex !important;
    align-items: center !important;
    font-weight: 400 !important;
    line-height: 16px !important;
  }}
  /* Streamlit reserves a bold ::after so active tabs don't jump width.
     Font weight stays 400 here, and that ghost shifts the label above the icon. */
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a span::after {{
    content: none !important;
    display: none !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a::before {{
    content: "";
    width: 15px;
    height: 15px;
    flex: 0 0 15px;
    background-color: {HOME_TEXT_MUTED};
    -webkit-mask: var(--att-nav-icon) center / 15px 15px no-repeat;
    mask: var(--att-nav-icon) center / 15px 15px no-repeat;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a[aria-current="page"] {{
    background: {HOME_CARD} !important;
    color: {HOME_TEXT} !important;
    font-weight: 400 !important;
    box-shadow: inset 0 0 0 1px var(--color-border-subtle, rgba(255, 255, 255, 0.08)) !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a[aria-current="page"]::before {{
    background-color: {HOME_ACCENT};
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a:hover {{
    background: {HOME_CARD_HOVER} !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a:focus-visible,
  .stApp:has(.att-shell-v2) [data-testid="stSidebarCollapseButton"] button:focus-visible,
  .stApp:has(.att-shell-v2) [data-testid="stExpandSidebarButton"]:focus-visible,
  .stApp:has(.att-shell-v2) [data-testid="stExpandSidebarButton"] button:focus-visible {{
    outline: 2px solid {HOME_ACCENT} !important;
    outline-offset: 2px !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] {{
    width: 100% !important;
    max-width: 216px !important;
    margin: 4px 0 0 !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stWidgetLabel"] {{
    display: flex !important;
    align-items: center !important;
    gap: 6px !important;
    width: auto !important;
    max-width: 100% !important;
    margin: 0 0 6px !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{
    color: {HOME_TEXT_MUTED} !important;
    font-size: 11px !important;
    line-height: 16px !important;
    font-weight: 500 !important;
    letter-spacing: 0.04em !important;
    text-transform: uppercase !important;
    overflow: visible !important;
    white-space: nowrap !important;
  }}
  /* macOS 2-segment control for Lite / Pro while keeping Streamlit radio DOM intact */
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {{
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 2px !important;
    width: 100% !important;
    padding: 2px !important;
    border-radius: 8px !important;
    background: var(--color-bg-inset, {HOME_ART}) !important;
    border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.08)) !important;
    min-height: 28px !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label {{
    flex: 1 1 0 !important;
    justify-content: center !important;
    align-items: center !important;
    height: 24px !important;
    margin: 0 !important;
    padding: 0 8px !important;
    border-radius: 6px !important;
    cursor: pointer !important;
    transition: background-color 120ms ease, color 120ms ease !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label > div:first-child {{
    position: absolute !important;
    opacity: 0 !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) {{
    background: {HOME_CARD_HOVER} !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.22) !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label,
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] p {{
    color: {HOME_TEXT_MUTED} !important;
    font-size: 12.5px !important;
    line-height: 16px !important;
    font-weight: 500 !important;
    letter-spacing: 0 !important;
    text-transform: none !important;
    white-space: nowrap !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) p {{
    color: {HOME_TEXT} !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadioOption"] {{
    display: flex !important;
    align-items: center !important;
    margin: 0 !important;
    padding: 0 !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadioOption"] > div,
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div {{
    display: flex !important;
    align-items: center !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stRadioOption"] p {{
    margin: 0 !important;
    padding: 0 !important;
    line-height: 16px !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stWidgetLabel"] [data-testid="stTooltipIcon"] {{
    display: inline-flex !important;
    align-items: center !important;
    margin: 0 !important;
    line-height: 0 !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
    width: 100% !important;
    max-width: 216px !important;
    margin: 8px 0 0 !important;
    overflow: visible !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{
    color: {HOME_TEXT_META} !important;
    font-size: 12px !important;
    line-height: 16px !important;
    font-weight: 400 !important;
    letter-spacing: 0.03px !important;
    text-transform: none !important;
    white-space: normal !important;
    overflow-wrap: anywhere !important;
  }}
  .stApp:has(.att-shell-v2) [data-testid="stSidebar"] button:active {{
    transform: none !important;
  }}
{icon_rules}
  @media (prefers-reduced-motion: reduce) {{
    .stApp:has(.att-shell-v2) [data-testid="stSidebarNav"] a {{
      transition-duration: 0ms !important;
    }}
  }}
"""
