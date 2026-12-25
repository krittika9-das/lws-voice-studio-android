"""Krittika Voice Studio — Android app launcher.

studio.py itself is copied from the original Windows version and runs
UNCHANGED. branding.py cleans its HTML at runtime for Krittika Studio, and
this file only points it at the right folders on Android and tells the app
which port to open in its WebView.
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

    # Android has no system CA bundle that Python's OpenSSL can read, so
    # HTTPS (Edge TTS, Google backup, Fish Audio) would fail verification.
    # certifi is bundled by Chaquopy's pip step -> point OpenSSL at it.
    try:
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:
        pass

    # studio.py stores profiles/output under %LOCALAPPDATA% on Windows;
    # on Android that is the app's internal storage (same as HOME).
    os.environ["LOCALAPPDATA"] = home

    # Put our bundled ffmpeg on PATH so studio.py's ffmpeg_path() finds it.
    current = os.environ.get("PATH", "")
    if bin_dir not in current.split(os.pathsep):
        os.environ["PATH"] = bin_dir + os.pathsep + current

    import studio
    # Clean the original HTML: Krittika Studio branding only, no third-party
    # names, social links, promo ribbon or ads (studio.py stays untouched).
    import branding
    branding.apply(studio)
    # v3.0 extras: character presets, name-based dialogue, pronunciation
    # dictionary, background music + Studio Clear, history manager, backup,
    # TXT import/draft (studio.py itself stays untouched).
    import features
    features.apply(studio)

    # Data files (silence mp3s, profile.jpg, music/*.mp3) are copied here from assets.
    studio.ROOT = pathlib.Path(assets)

    _setup_ffmpeg(studio, home, bin_dir)

    # The app shows the UI itself, so don't try to open a browser.
    import webbrowser
    webbrowser.open = lambda url: False
    return studio


def _setup_ffmpeg(studio, home, bin_dir):
    """Point studio.ffmpeg_path() at the executable copy of ffmpeg.

    Android 10+ blocks executing files from the app's writable home
    directory (files/bin/ffmpeg -> PermissionError), so ffmpeg is packaged
    as lib/arm64-v8a/libffmpeg.so and extracted by the OS to
    nativeLibraryDir, where execution is allowed.
    """
    native_dir = ""
    marker = os.path.join(home, "native_lib_dir.txt")
    try:
        with open(marker, "r", encoding="utf-8") as f:
            native_dir = f.read().strip()
    except OSError:
        pass

    candidates = []
    if native_dir:
        candidates.append(os.path.join(native_dir, "libffmpeg.so"))
    # Fallback: look for the native lib directory next to the APK path
    # reported by Android via /proc/self/maps (libchaquopy_java.so lives there).
    candidates.extend(_scan_native_dirs())

    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            studio.ffmpeg_path = lambda p=path: p
            # Also expose it as `ffmpeg` on PATH for shutil.which('ffmpeg').
            try:
                os.makedirs(bin_dir, exist_ok=True)
                link = os.path.join(bin_dir, "ffmpeg")
                if os.path.lexists(link):
                    os.remove(link)
                os.symlink(path, link)
            except OSError:
                pass
            return


def _scan_native_dirs():
    """Find nativeLibraryDir via the mapped libchaquopy_java.so path."""
    found = []
    try:
        with open("/proc/self/maps", "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if "libchaquopy_java.so" in line:
                    path = line.split()[-1]
                    d = os.path.dirname(path)
                    if d and d not in found:
                        found.append(d)
    except OSError:
        pass
    return [os.path.join(d, "libffmpeg.so") for d in found]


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
