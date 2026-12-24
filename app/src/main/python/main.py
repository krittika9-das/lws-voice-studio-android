"""LWS Voice Studio — Android app launcher.

studio.py itself is copied from the Windows version and runs UNCHANGED.
This file only points it at the right folders on Android and tells the
app which port to open in its WebView.
"""
import os
import pathlib
import socket
import threading
import time


def _setup():
    home = os.environ.get("HOME", "")
    assets = os.path.join(home, "assets")
    bin_dir = os.path.join(home, "bin")

    # studio.py stores profiles/output under %LOCALAPPDATA% on Windows;
    # on Android that is the app's internal storage (same as HOME).
    os.environ["LOCALAPPDATA"] = home

    # Put our bundled ffmpeg on PATH so studio.py's ffmpeg_path() finds it.
    current = os.environ.get("PATH", "")
    if bin_dir not in current.split(os.pathsep):
        os.environ["PATH"] = bin_dir + os.pathsep + current

    import studio
    # Data files (silence mp3s, profile.jpg) are copied here from assets.
    studio.ROOT = pathlib.Path(assets)

    # The app shows the UI itself, so don't try to open a browser.
    import webbrowser
    webbrowser.open = lambda url: False
    return studio


def start():
    """Start the voice studio server and return the port it listens on."""
    studio = _setup()

    # Reserve a free port and tell studio.py to use it (studio.py unchanged).
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    studio.PORT = port
    threading.Thread(target=studio.main, daemon=True).start()

    # Wait until the server is actually accepting connections.
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            conn = socket.create_connection(("127.0.0.1", port), timeout=0.4)
            conn.close()
            return port
        except OSError:
            time.sleep(0.2)
    return port
