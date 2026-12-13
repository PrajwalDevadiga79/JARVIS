import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser

import bottle
import eel
import gevent

from backend.auth import recoganize
import backend.command  # noqa: F401 - register @eel.expose functions
import backend.feature  # noqa: F401 - register @eel.expose functions
from backend.command import speak
from backend.feature import playAssistantSound


def _ensure_venv():
    """Re-launch using the local venv Python if required packages are missing."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    venv_python = os.path.join(base_dir, "venv", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        return
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(os.path.abspath(venv_python)):
        return
    try:
        import eel as _eel  # noqa: F401
        import pyttsx3  # noqa: F401
        import speech_recognition  # noqa: F401
        import google.generativeai  # noqa: F401
    except ImportError:
        result = subprocess.run([venv_python, os.path.abspath(__file__), *sys.argv[1:]])
        sys.exit(result.returncode)


def _find_available_port(preferred=8000):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sock.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_server(host, port, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.25):
                return True
        except OSError:
            eel.sleep(0.05)
    return False


def _launch_browser(url):
    edge_candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in edge_candidates:
        if candidate and os.path.exists(candidate):
            try:
                subprocess.Popen([candidate, f"--app={url}"])
                return
            except Exception:
                pass
    webbrowser.open(url)


def _complete_login_transition():
    eel.hideFaceAuth()
    eel.DisplayStartStatus("Face recognized successfully")
    eel.sleep(0.05)
    speak("Face recognized successfully", show_siri=False, log_chat=False)
    eel.sleep(0.8)

    eel.hideFaceAuthSuccess()
    eel.DisplayStartStatus("Welcome to your Assistant")
    eel.sleep(0.05)
    speak("Welcome to your Assistant", show_siri=False, log_chat=False)
    eel.sleep(0.8)

    eel.showChat()
    eel.hideStart()
    playAssistantSound()


def _run_face_auth():
    eel.DisplayStartStatus("Ready for face authentication")
    eel.sleep(0.05)
    speak("Ready for face authentication", show_siri=False, log_chat=False)

    flag = gevent.get_hub().threadpool.spawn(recoganize.AuthenticateFace).get()
    if flag == 1:
        _complete_login_transition()
    else:
        eel.DisplayStartStatus("Face not recognized. Retry or continue below.")
        eel.showFaceAuthRetry()
        eel.sleep(0.05)
        speak("Face not recognized. Please try again or continue manually.", show_siri=False, log_chat=False)


def start():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(base_dir, "frontend")
    eel.init(frontend_dir)

    shutdown_flag = {"exit": False}
    app = bottle.Bottle()

    @app.route("/api/trigger-mic", method=["GET", "POST"])
    def trigger_mic_route():
        if not eel._websockets:
            return {"status": "no_clients"}
        try:
            eel.triggerMic()
            return {"status": "ok"}
        except Exception as exc:
            return {"status": "error", "detail": str(exc)}

    @eel.expose
    def init():
        eel.hideLoader()
        eel.DisplayStartStatus("Welcome to Jarvis")
        eel.sleep(0.05)
        playAssistantSound()
        speak("Welcome to Jarvis", show_siri=False, log_chat=False)
        _run_face_auth()

    @eel.expose
    def retryFaceAuth():
        eel.hideFaceAuthRetry()
        eel.DisplayStartStatus("Retrying face authentication...")
        eel.sleep(0.05)
        _run_face_auth()

    @eel.expose
    def skipFaceAuth():
        eel.hideFaceAuthRetry()
        eel.DisplayStartStatus("Welcome to your Assistant")
        eel.sleep(0.05)
        speak("Welcome to your Assistant", show_siri=False, log_chat=False)
        eel.showChat()
        eel.hideStart()
        playAssistantSound()

    @eel.expose
    def getApiKeysStatus():
        import backend.env as env_mod
        gem = getattr(env_mod, "GEMINI_API_KEY", "") or ""
        pico = getattr(env_mod, "PICOVOICE_ACCESS_KEY", "") or ""
        return {
            "gemini_masked": f"...{gem[-4:]}" if len(gem) >= 4 else "Not set",
            "picovoice_masked": f"...{pico[-4:]}" if len(pico) >= 4 else "Not set",
        }

    @eel.expose
    def saveApiKeys(gemini_key="", picovoice_key=""):
        import backend.env as env_mod
        gem = gemini_key.strip() or getattr(env_mod, "GEMINI_API_KEY", "")
        pico = picovoice_key.strip() or getattr(env_mod, "PICOVOICE_ACCESS_KEY", "")

        env_path = os.path.join(base_dir, "backend", "env.py")
        with open(env_path, "w", encoding="utf-8") as f:
            f.write(f"PICOVOICE_ACCESS_KEY = {pico!r}\n")
            f.write(f"GEMINI_API_KEY = {gem!r}\n")

        env_mod.PICOVOICE_ACCESS_KEY = pico
        env_mod.GEMINI_API_KEY = gem
        return {"status": "saved"}

    def on_close(_page, open_sockets):
        if len(open_sockets) == 0:
            def _confirm_exit():
                eel.sleep(1.5)
                if len(eel._websockets) == 0:
                    shutdown_flag["exit"] = True
            eel.spawn(_confirm_exit)

    port = _find_available_port(8000)
    os.environ["JARVIS_PORT"] = str(port)
    port_file = os.path.join(tempfile.gettempdir(), "jarvis_port.txt")
    try:
        with open(port_file, "w", encoding="utf-8") as pf:
            pf.write(str(port))
    except OSError:
        pass

    url = f"http://localhost:{port}/index.html"

    eel.start(
        "index.html",
        mode=None,
        host="localhost",
        port=port,
        block=False,
        app=app,
        close_callback=on_close,
    )

    _wait_for_server("127.0.0.1", port, timeout=5.0)
    _launch_browser(url)

    try:
        while not shutdown_flag["exit"]:
            eel.sleep(0.5)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        try:
            if os.path.exists(port_file):
                os.remove(port_file)
        except OSError:
            pass


if __name__ == "__main__":
    _ensure_venv()
    start()
