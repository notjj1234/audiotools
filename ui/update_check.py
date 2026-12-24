"""Tell the user when a newer version is out. Asks at most once a day, and only
the installed app asks: running from source never touches the network."""

from __future__ import annotations

import json
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path

from ui.common import DATA_DIR, desktop_app_version

RELEASES_URL = "https://github.com/notjj1234/audiotools/releases"
# Not releases/latest: that skips anything marked Pre-release.
_LIST_URL = "https://api.github.com/repos/notjj1234/audiotools/releases?per_page=10"
_STATE_FILENAME = "update_check.json"
_DAY_SEC = 24 * 60 * 60
_TIMEOUT_SEC = 10
_lock = threading.Lock()


def _state_path() -> Path:
    return DATA_DIR / _STATE_FILENAME


def _read() -> dict:
    try:
        data = json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _update(**fields: object) -> None:
    with _lock:
        data = {**_read(), **fields}
        try:
            _state_path().write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass


def _version_tuple(text: str) -> tuple[int, ...]:
    match = re.search(r"\d+(?:\.\d+)+", text or "")
    return tuple(int(part) for part in match.group().split(".")) if match else ()


def checks_enabled() -> bool:
    return _read().get("enabled") is not False


def set_checks_enabled(enabled: bool) -> None:
    _update(enabled=bool(enabled))


def available_update() -> str | None:
    """The newer version's number, or None. Reads what the last check saved."""
    state = _read()
    latest = str(state.get("latest") or "")
    if state.get("enabled") is False or not latest:
        return None
    return latest if _version_tuple(latest) > _version_tuple(desktop_app_version()) else None


def check_now() -> None:
    """Ask GitHub for the newest release. Sends no details about the user or songs."""
    latest = ""
    try:
        request = urllib.request.Request(
            _LIST_URL,
            headers={"User-Agent": "desktop-app", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SEC) as response:
            releases = json.loads(response.read(1_000_000))
        newest = max((_version_tuple(str(item.get("tag_name") or "")) for item in releases), default=())
        latest = ".".join(str(part) for part in newest)
    except (OSError, ValueError, AttributeError, TypeError):
        pass  # Offline, or nothing published yet. Tomorrow's check tries again.
    fields: dict[str, object] = {"checked_at": time.time()}
    if latest:
        fields["latest"] = latest
    _update(**fields)


def start_daily_check() -> None:
    """Check in the background if the last check is over a day old."""
    if not getattr(sys, "frozen", False):
        return
    state = _read()
    checked = state.get("checked_at")
    recent = isinstance(checked, int | float) and 0 <= time.time() - checked < _DAY_SEC
    if recent or state.get("enabled") is False:
        return
    # Marked first, so the next rerun does not start a second check.
    _update(checked_at=time.time())
    threading.Thread(target=check_now, name="update-check", daemon=True).start()
