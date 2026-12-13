import multiprocessing
import os
import subprocess
import sys


def _ensure_venv():
    """Re-launch using the local venv Python if required packages are missing."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    venv_python = os.path.join(base_dir, "venv", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        return
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(os.path.abspath(venv_python)):
        return
    try:
        import eel  # noqa: F401
        import pyttsx3  # noqa: F401
        import speech_recognition  # noqa: F401
        import google.generativeai  # noqa: F401
    except ImportError:
        result = subprocess.run([venv_python, os.path.abspath(__file__), *sys.argv[1:]])
        sys.exit(result.returncode)


def startJarvis():
    print("Process 1 Starting...")
    from main import start
    start()


def listenHotword():
    print("Process 2 Starting...")
    from backend.feature import hotword
    hotword()


if __name__ == "__main__":
    _ensure_venv()
    process1 = multiprocessing.Process(target=startJarvis)
    process2 = multiprocessing.Process(target=listenHotword)
    process1.start()
    process2.start()
    try:
        process1.join()
    except KeyboardInterrupt:
        print("\nReceived keyboard interrupt, shutting down...")
    finally:
        for p, name in [(process1, "Process 1"), (process2, "Process 2")]:
            if p.is_alive():
                p.terminate()
                p.join(timeout=3)
                if p.is_alive():
                    p.kill()
                    p.join()
                print(f"{name} terminated.")
        print("System is terminated.")
