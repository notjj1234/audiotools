"""Streamlit page: Settings — appearance + legal / local data (compliance)."""

from __future__ import annotations

import platform
import webbrowser
from urllib.parse import quote

import streamlit as st

from audio_to_tab.edition import desktop_edition
from ui.common import (
    DATA_DIR,
    clear_all_local_runs,
    desktop_app_version,
    legal_docs_dir,
    list_recent_runs,
)
from ui.desktop_export import open_path_in_os
from ui.isolate_jobs import prune_region_previews, reclaim_checkpoints, sweep_uploads
from ui.library_song import empty_library_trash, trash_usage
from ui.studio_panel import render_library_tools
from ui.isolate_state import (
    THEME_MODE_KEY,
    is_pro_mode,
    save_theme_state,
)
from ui.update_check import checks_enabled, set_checks_enabled

_CONTACT = "orallojohnjames@gmail.com"
# The launcher keeps its logs beside the song folder.
_LOG_DIR = DATA_DIR.parent / "logs"

_MODE_LABELS = {"light": "Light", "dark": "Dark", "system": "System"}

_STORAGE_FLASH_KEY = "settings_storage_flash"

_LEGAL_FILES = (
    ("Privacy policy", "privacy.md"),
    ("Terms of service", "terms.md"),
    ("Refund policy", "refund.md"),
    ("Cookie policy", "cookies.md"),
    ("Notices (fonts & images)", "NOTICES.md"),
    ("Third-party SDKs", "THIRD_PARTY_SDKS.md"),
)
_LEGAL_TITLES = [title for title, _ in _LEGAL_FILES]
_LEGAL_BY_TITLE = {title: filename for title, filename in _LEGAL_FILES}


def _persist_theme() -> None:
    # Streamlit calls on_change with no arguments. The widget value is already
    # in session_state, so this wrapper supplies the mapping save_theme_state needs.
    save_theme_state(st.session_state)


def _format_bytes(size: int) -> str:
    if size >= 1024**3:
        return f"{size / 1024**3:.1f} GB"
    return f"{size / 1024**2:.1f} MB"


def _setting_row(title: str, detail: str):
    """A line of text with room for one control on the right."""
    text_col, action_col = st.columns([3, 1], vertical_alignment="center")
    text_col.markdown(f"**{title}**  \n{detail}")
    return action_col


def _confirmed(column, label: str, *, warning: str, action: str, key: str) -> bool:
    """Two steps for anything permanent: open, then press the named action."""
    with column.popover(label, width="stretch"):
        st.write(warning)
        return st.button(action, type="primary", key=key)


def _render_storage() -> None:
    st.subheader("Storage")
    # The result is flashed through session_state so the rerun can redraw the totals.
    flash = st.session_state.pop(_STORAGE_FLASH_KEY, None)
    if flash:
        message, is_error = flash
        (st.error if is_error else st.success)(message)

    count, size = trash_usage(DATA_DIR)
    songs = f"{count} song{'' if count == 1 else 's'}, {_format_bytes(size)}" if count else "None"
    trash_row = _setting_row("Deleted songs", songs)
    # Nothing to empty, no button: a greyed-out one still looked pressable.
    if count and _confirmed(
        trash_row,
        "Empty",
        warning="Deleted songs can't be recovered after this.",
        action="Delete for good",
        key="settings_empty_trash",
    ):
        purged, failed = empty_library_trash(DATA_DIR)
        if failed:
            message = f"Removed {purged} deleted song(s); {failed} could not be removed."
        else:
            message = f"Permanently removed {purged} deleted song(s)."
        st.session_state[_STORAGE_FLASH_KEY] = (message, bool(failed))
        st.rerun()

    if _confirmed(
        _setting_row("Leftover files", "Working files the app no longer needs. Your songs are kept."),
        "Free up space",
        warning=(
            "Removes working files and upload copies older than 7 days. To separate one "
            "of those songs another way, add its file again."
        ),
        action="Remove leftovers",
        key="settings_reclaim",
    ):
        jobs_pruned, freed = reclaim_checkpoints()
        uploads, upload_bytes = sweep_uploads()
        preview_bytes = prune_region_previews(max_bytes=0)
        total = freed + upload_bytes + preview_bytes
        st.session_state[_STORAGE_FLASH_KEY] = (
            f"Freed {_format_bytes(total)}: {jobs_pruned} finished job(s), "
            f"{uploads} old upload(s), {_format_bytes(preview_bytes)} of previews.",
            False,
        )
        st.rerun()

    if list_recent_runs("tab_pdf", limit=1) and _confirmed(
        _setting_row("Saved guitar tabs", "Tabs made with Tab PDF. Your songs are kept."),
        "Clear",
        warning="These tabs can't be recovered after this.",
        action="Delete for good",
        key="settings_clear_runs",
    ):
        deleted, failed = clear_all_local_runs()
        message = f"Removed {deleted} saved tab(s)."
        if failed:
            message += f" {failed} could not be removed."
        st.session_state[_STORAGE_FLASH_KEY] = (message, bool(failed))
        st.rerun()


def _report_mail() -> str:
    """A started email: version and computer, so the first reply need not ask."""
    body = (
        "What were you doing when it went wrong?\n\n\nWhat happened instead?\n\n\n---\n"
        f"Audio Tools {desktop_app_version()} ({desktop_edition()})\n{platform.platform()}\n"
    )
    subject = quote("Audio Tools problem")
    return f"mailto:{_CONTACT}?subject={subject}&body={quote(body)}"


def _render_report() -> None:
    column = _setting_row("Something not working?", "Send the developer a note.")
    with column.popover("Report a problem", width="stretch"):
        st.write(f"This starts an email to {_CONTACT}. Nothing is sent until you send it.")
        if st.button("Write the email", type="primary", key="settings_report_email"):
            try:
                opened = webbrowser.open(_report_mail())
            except webbrowser.Error:
                opened = False
            if not opened:
                st.warning(f"Could not open an email app. Write to {_CONTACT} instead.")
        if _LOG_DIR.is_dir():
            if st.button("Show log files", key="settings_report_logs"):
                open_path_in_os(_LOG_DIR)
            st.caption("Attach these if you can. They can include song and folder names.")


def _save_update_choice() -> None:
    set_checks_enabled(bool(st.session_state.get("settings_update_check")))


def _render_about() -> None:
    st.subheader("About")
    _render_report()
    st.toggle(
        "Tell me when there is a new version",
        value=checks_enabled(),
        key="settings_update_check",
        on_change=_save_update_choice,
        help="Checks once a day. Nothing about you or your songs is sent.",
    )
    legal_root = legal_docs_dir()
    if not legal_root.is_dir():
        st.caption("Privacy, terms and licence documents are not included in this copy of the app.")
        return
    with st.expander("Privacy, terms and licences", expanded=False):
        st.caption("Demo draft · not legal advice")
        selected = st.selectbox(
            "Document",
            options=_LEGAL_TITLES,
            key="settings_legal_doc",
        )
        path = legal_root / _LEGAL_BY_TITLE[selected]
        if path.is_file():
            st.markdown(path.read_text(encoding="utf-8"))
        else:
            st.info(f"That document file is missing ({path.name}).")


def main() -> None:
    st.title("Settings", anchor=False)
    current_mode = st.session_state.get(THEME_MODE_KEY, "dark")
    if current_mode not in _MODE_LABELS:
        current_mode = "dark"
    st.subheader("Appearance")
    st.radio(
        "Appearance",
        options=list(_MODE_LABELS.keys()),
        format_func=lambda key: _MODE_LABELS[key],
        index=list(_MODE_LABELS.keys()).index(current_mode),
        key=THEME_MODE_KEY,
        horizontal=True,
        on_change=_persist_theme,
        label_visibility="collapsed",
    )
    _render_storage()
    # These folders only hold Song studio saves, and Song studio is a Pro tool.
    if is_pro_mode(st.session_state):
        render_library_tools()
    _render_about()


if __name__ == "__main__":
    main()
