"""Start a built app's local server and load its pages, the way a window would.

    python packaging/check_app_opens.py dist/AudioTools/AudioTools

Exits non-zero when the server does not come up or a page raises. Uses a
throwaway home folder, so it never sees anyone's songs.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from streamlit.proto.BackMsg_pb2 import BackMsg
from streamlit.proto.ForwardMsg_pb2 import ForwardMsg
from websockets.sync.client import connect

START_TIMEOUT_SEC = 180
PAGE_TIMEOUT_SEC = 120


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_server(server: subprocess.Popen, port: int) -> None:
    deadline = time.monotonic() + START_TIMEOUT_SEC
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise SystemExit(f"The app quit on its own with code {server.returncode}.")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=2):
                return
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    raise SystemExit(f"The app did not answer within {START_TIMEOUT_SEC} seconds.")


def _load_page(socket_, page_hash: str) -> tuple[list, list[str]]:
    """Run one page. Returns the app's page list and any errors it showed."""
    message = BackMsg()
    message.rerun_script.page_script_hash = page_hash
    socket_.send(message.SerializeToString())
    pages: list = []
    errors: list[str] = []
    deadline = time.monotonic() + PAGE_TIMEOUT_SEC
    while True:
        forward = ForwardMsg()
        forward.ParseFromString(socket_.recv(timeout=max(0.1, deadline - time.monotonic())))
        kind = forward.WhichOneof("type")
        if kind == "navigation":
            pages = list(forward.navigation.app_pages)
        elif kind == "delta" and forward.delta.new_element.WhichOneof("type") == "exception":
            shown = forward.delta.new_element.exception
            errors.append(f"{shown.type}: {shown.message}")
        elif kind == "session_event" and forward.session_event.HasField(
            "script_compilation_exception"
        ):
            errors.append(forward.session_event.script_compilation_exception.message)
        elif kind == "script_finished":
            finished = ForwardMsg.ScriptFinishedStatus.Name(forward.script_finished)
            if finished == "FINISHED_SUCCESSFULLY":
                return pages, errors
            if finished == "FINISHED_WITH_COMPILE_ERROR":
                return pages, errors or [finished]


def main(executable: str) -> int:
    port = _free_port()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = {
            **os.environ,
            "HOME": home,
            "USERPROFILE": home,
            "LOCALAPPDATA": str(Path(home) / "AppData" / "Local"),
            "AUDIO_TOOLS_SERVER_ROLE": "1",
            "AUDIO_TOOLS_SERVER_PORT": str(port),
        }
        server = subprocess.Popen([str(Path(executable).resolve())], env=env)
        try:
            _wait_for_server(server, port)
            origin = f"http://127.0.0.1:{port}"
            with connect(
                f"ws://127.0.0.1:{port}/_stcore/stream",
                origin=origin,
                subprotocols=["streamlit"],
                max_size=None,
            ) as socket_:
                pages, errors = _load_page(socket_, "")
                if not pages:
                    errors.append("The app opened without any pages.")
                for page in (page for page in pages if not page.is_hidden):
                    print("page:", page.page_name)
                    errors += _load_page(socket_, page.page_script_hash)[1]
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=15)
    for error in errors:
        print("error:", error)
    print("The app did not open cleanly." if errors else "The app opens.")
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
