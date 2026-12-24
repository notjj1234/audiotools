"""Streamlit draws its own widgets, so it must follow the app's Light / Dark choice.

It was pinned to dark in .streamlit/config.toml: Light mode then painted cream text
on a cream sidebar and a navy mixer in a cream page.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from ui.isolate_state import THEME_MODE_KEY, native_theme_options

ROOT = Path(__file__).resolve().parents[1]


def _luminance(value: str) -> float:
    channels = [int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_native_text_is_readable_on_both_grounds(mode: str):
    options = native_theme_options({THEME_MODE_KEY: mode})
    assert options["base"] == mode
    for ground in ("backgroundColor", "secondaryBackgroundColor"):
        assert _contrast(options["textColor"], options[ground]) >= 7
    assert _contrast(options["codeTextColor"], options["codeBackgroundColor"]) >= 7


def test_dark_matches_the_config_file_so_the_default_never_reruns():
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    section = config.split("[theme]", 1)[1].split("\n[", 1)[0]
    saved = dict(re.findall(r'^(\w+) = "([^"]+)"', section, re.M))
    options = native_theme_options({THEME_MODE_KEY: "dark"})
    assert {k: v.casefold() for k, v in options.items()} == {k: v.casefold() for k, v in saved.items()}


def test_app_applies_the_native_theme_before_drawing():
    app = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")
    assert -1 < app.find("\nload_theme_state(st.session_state)") < app.find("apply_native_theme(st.session_state)")
    assert app.find("apply_native_theme(st.session_state)") < app.find("\n    pg.run()")


def test_apply_reports_a_change_once(monkeypatch):
    from ui import isolate_state
    from streamlit import config

    store = {f"theme.{k}": v for k, v in native_theme_options({THEME_MODE_KEY: "dark"}).items()}
    monkeypatch.setattr(config, "get_option", lambda key: store.get(key))
    monkeypatch.setattr(config, "set_option", lambda key, value: store.__setitem__(key, value))
    assert isolate_state.apply_native_theme({THEME_MODE_KEY: "dark"}) is False
    assert isolate_state.apply_native_theme({THEME_MODE_KEY: "light"}) is True
    assert store["theme.base"] == "light"
    assert isolate_state.apply_native_theme({THEME_MODE_KEY: "light"}) is False


def test_light_shell_and_home_text_is_readable():
    """The rail kept its dark-mode ink, so its labels vanished on the cream."""
    from ui.design_tokens import home_flag_css, home_theme_vars

    dark, light = home_flag_css(), home_flag_css("light")
    assert home_flag_css("dark") == dark
    assert "color: #F5F5F7" in dark and "color: #F5F5F7" not in light
    assert "color: #1D1D1F" in light
    assert "background: #F5F5F7" in light

    assert home_theme_vars("dark") == {}
    tokens = home_theme_vars("light")
    for ground in ("--home-bg", "--home-card", "--home-wash-hover"):
        for ink in ("--home-text", "--home-text-secondary", "--home-text-meta", "--home-chip", "--home-icon"):
            assert _contrast(tokens[ink], tokens[ground]) >= 4.5, (ink, ground)
