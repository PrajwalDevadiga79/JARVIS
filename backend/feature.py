import ctypes
from datetime import datetime
import importlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
from urllib.parse import quote
import webbrowser

import eel
import playsound
import pvporcupine
import pyaudiowpatch as pyaudio

from backend.command import speak
from backend.config import ASSISTANT_NAME
from backend.db import get_connection
import backend.env as env_mod
from backend.helper import extract_search_term, remove_words

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _get_short_path(path):
    try:
        buf = ctypes.create_unicode_buffer(260)
        res = ctypes.windll.kernel32.GetShortPathNameW(path, buf, 260)
        if res and buf.value:
            return buf.value
    except Exception:
        pass
    return path


def _play_sound_worker(sound_path):
    try:
        short_path = _get_short_path(sound_path)
        playsound.playsound(short_path)
    except Exception as exc:
        print(f"[Audio] Could not play startup sound: {exc}")


@eel.expose
def playAssistantSound():
    music_path = os.path.join(BASE_DIR, "frontend", "assets", "audio", "start_sound.mp3")
    if not os.path.exists(music_path):
        print(f"[Audio] Sound file missing: {music_path}")
        return
    threading.Thread(target=_play_sound_worker, args=(music_path,), daemon=True).start()


def _normalize_url(url):
    url = url.strip()
    if not re.match(r"^https?://", url, re.IGNORECASE):
        return "https://" + url
    return url


@eel.expose
def openCommand(query):
    cleaned = str(query).lower()
    cleaned = re.sub(rf"\b{re.escape(ASSISTANT_NAME.lower())}\b", "", cleaned)
    cleaned = re.sub(r"\bopen\b", "", cleaned)
    app_name = re.sub(r"\s+", " ", cleaned).strip()

    if not app_name:
        speak("Please specify what you want me to open.")
        return

    try:
        with get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                "SELECT path FROM sys_command WHERE LOWER(name) = ?",
                (app_name,),
            )
            sys_results = cursor.fetchall()
            for (sys_path,) in sys_results:
                if sys_path and (os.path.exists(sys_path) or shutil.which(sys_path)):
                    speak(f"Opening {app_name}")
                    os.startfile(sys_path)
                    return

            cursor.execute(
                "SELECT url FROM web_command WHERE LOWER(name) = ?",
                (app_name,),
            )
            web_results = cursor.fetchall()
            if web_results:
                url = _normalize_url(web_results[0][0])
                speak(f"Opening {app_name}")
                webbrowser.open(url)
                return

        common_web = {
            "youtube": "https://www.youtube.com",
            "google": "https://www.google.com",
            "gmail": "https://mail.google.com",
            "github": "https://github.com",
            "chatgpt": "https://chatgpt.com",
            "whatsapp": "https://web.whatsapp.com",
        }
        if app_name in common_web:
            speak(f"Opening {app_name}")
            webbrowser.open(common_web[app_name])
            return

        if re.match(r"^[a-z0-9.-]+\.(com|org|net|io|in|edu|gov)(/.*)?$", app_name):
            speak(f"Opening {app_name}")
            webbrowser.open(_normalize_url(app_name))
            return

        common_apps = {
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "notepad": "notepad.exe",
            "paint": "mspaint.exe",
            "cmd": "cmd.exe",
            "command prompt": "cmd.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "settings": "ms-settings:",
        }
        target = common_apps.get(app_name, app_name)
        resolved = shutil.which(target) or shutil.which(target + ".exe")
        if resolved or target.startswith("ms-"):
            speak(f"Opening {app_name}")
            os.startfile(resolved or target)
            return

        # Check Windows App Paths registry
        try:
            import winreg

            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for exe_name in (target, f"{target}.exe"):
                    try:
                        with winreg.OpenKey(
                            root,
                            rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}",
                        ) as key:
                            app_path, _ = winreg.QueryValueEx(key, None)
                            if app_path and os.path.exists(app_path.strip('"')):
                                speak(f"Opening {app_name}")
                                os.startfile(app_path.strip('"'))
                                return
                    except OSError:
                        pass
        except Exception:
            pass

        # Check Start Menu / Store apps via PowerShell Get-StartApps
        try:
            ps_script = (
                "$q = $env:JARVIS_APP_QUERY; "
                "$m = Get-StartApps | Where-Object { $_.Name -like ('*' + $q + '*') } | Select-Object -First 1 -ExpandProperty AppID; "
                "if ($m) { Write-Output $m }"
            )
            env_copy = os.environ.copy()
            env_copy["JARVIS_APP_QUERY"] = app_name
            ps_res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=5,
                env=env_copy,
            )
            app_id = (ps_res.stdout or "").strip()
            if ps_res.returncode == 0 and app_id:
                speak(f"Opening {app_name}")
                os.startfile(f"shell:AppsFolder\\{app_id}")
                return
        except Exception:
            pass

        speak(f"Sorry, I could not find {app_name}.")
    except Exception as exc:
        print(f"openCommand error: {exc}")
        speak("Something went wrong while opening that.")


@eel.expose
def youtube(query):
    search_term = extract_search_term(query)
    if not search_term:
        speak("Opening YouTube")
        webbrowser.open("https://www.youtube.com")
        return

    speak(f"Playing {search_term} on YouTube")
    try:
        import pywhatkit as kit

        kit.playonyt(search_term)
    except Exception as exc:
        print(f"[YouTube] pywhatkit fallback to search URL: {exc}")
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote(search_term)}")


def _trigger_ui_mic():
    port_file = os.path.join(tempfile.gettempdir(), "jarvis_port.txt")
    port = "8000"
    try:
        if os.path.exists(port_file):
            with open(port_file, "r", encoding="utf-8") as pf:
                value = pf.read().strip()
                if value.isdigit():
                    port = value
    except OSError:
        pass

    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/trigger-mic", method="POST")
        with urllib.request.urlopen(req, timeout=2) as resp:
            if resp.status == 200:
                return
    except Exception as exc:
        print(f"[Hotword] HTTP trigger failed ({exc}), trying fallback hotkey.")

    try:
        import pyautogui

        pyautogui.hotkey("ctrl", "j")
    except Exception:
        pass


def _get_current_picovoice_key():
    try:
        importlib.reload(env_mod)
    except Exception:
        pass
    return (getattr(env_mod, "PICOVOICE_ACCESS_KEY", "") or "").strip()


def hotword():
    warned_key = None

    while True:
        access_key = _get_current_picovoice_key()
        if not access_key:
            if warned_key != "":
                print("[Hotword] PICOVOICE_ACCESS_KEY is empty. Waiting for key update...")
                warned_key = ""
            time.sleep(5)
            continue

        porcupine = None
        pa = None
        stream = None

        try:
            porcupine = pvporcupine.create(
                access_key=access_key,
                keywords=["jarvis", "alexa"],
            )

            pa = pyaudio.PyAudio()
            stream = pa.open(
                rate=porcupine.sample_rate,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=porcupine.frame_length,
            )

            print("Hotword listening (offline)...")
            warned_key = None

            while True:
                pcm = stream.read(
                    porcupine.frame_length,
                    exception_on_overflow=False,
                )
                pcm = struct.unpack_from("h" * porcupine.frame_length, pcm)

                if porcupine.process(pcm) >= 0:
                    print("Hotword detected!")
                    _trigger_ui_mic()
                    time.sleep(2)

        except Exception as exc:
            if warned_key != access_key:
                print(
                    f"[Hotword] Wake-word engine unavailable ({exc}). "
                    "Use the Mic button or Ctrl+J in the app, or update PICOVOICE_ACCESS_KEY in Settings."
                )
                warned_key = access_key
            time.sleep(5)
        finally:
            if stream:
                try:
                    stream.close()
                except Exception:
                    pass
            if pa:
                try:
                    pa.terminate()
                except Exception:
                    pass
            if porcupine:
                try:
                    porcupine.delete()
                except Exception:
                    pass


def findContact(query):
    words_to_remove = [
        ASSISTANT_NAME,
        "jarvis",
        "make",
        "a",
        "an",
        "to",
        "phone",
        "call",
        "send",
        "message",
        "whatsapp",
        "video",
        "voice",
        "on",
        "for",
        "please",
        "the",
        "with",
    ]

    before_message = re.split(r"\b(?:saying|that)\b", query, maxsplit=1, flags=re.IGNORECASE)[0]
    cleaned = remove_words(before_message, words_to_remove).strip().lower()

    if not cleaned:
        speak("Please specify a contact name.")
        return None, None

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name, phone FROM contacts WHERE LOWER(name) LIKE ?",
            (f"%{cleaned}%",),
        )
        result = cursor.fetchone()

    if not result:
        speak("Contact not found")
        return None, None

    name, phone = result
    phone = str(phone).replace(" ", "").replace("-", "").strip()
    if not phone.startswith("+"):
        phone = "+91" + phone

    return phone, name


@eel.expose
def whatsApp(phone, message, flag, name):
    """
    Semi-Automatic WhatsApp:
    - Opens WhatsApp Web
    - Prepares message
    - User confirms action manually
    """
    if not phone:
        speak("Invalid phone number")
        return

    phone_digits = str(phone).replace("+", "").replace(" ", "").strip()
    if not phone_digits.isdigit():
        speak("Invalid phone number")
        return

    if flag == "message":
        speak(f"Opening WhatsApp chat with {name}")
        url = f"https://wa.me/{phone_digits}?text={quote(str(message))}"
        webbrowser.open(url)
        speak("Message is ready. Please press Enter to send.")

    elif flag == "call":
        speak(f"Opening WhatsApp chat with {name}")
        url = f"https://wa.me/{phone_digits}"
        webbrowser.open(url)
        speak("WhatsApp is open. Please click the call button.")

    elif flag == "video":
        speak(f"Opening WhatsApp chat with {name}")
        url = f"https://wa.me/{phone_digits}"
        webbrowser.open(url)
        speak("WhatsApp is open. Please click the video call button.")

    else:
        speak("Unknown WhatsApp action")


def chat_with_bot(query):
    import google.generativeai as genai

    try:
        importlib.reload(env_mod)
    except Exception:
        pass

    api_key = (getattr(env_mod, "GEMINI_API_KEY", "") or "").strip()
    if not api_key:
        return "Gemini API key is missing. Please set GEMINI_API_KEY in Settings or backend/env.py."

    genai.configure(api_key=api_key, transport="rest")

    USER_NAME = "rajashekhar"
    BOT_NAME = "Jarvis"

    friends = {
        "sumit": "rajashekhar's friend",
        "vikas": "rajashekhar's friend and roomate",
        "sai teja": "rajashekhar's friend",
        "ravikiran": "rajashekhar's friend",
    }

    friend_lines = [
        f"If someone asks 'Who is {name}?' you should say '{name} is {relation}.'"
        for name, relation in friends.items()
    ]
    friends_prompt = "\n".join(friend_lines)

    system_prompt = (
        f"You are an intelligent AI assistant named {BOT_NAME}. "
        f"Your creator and main user is {USER_NAME}. "
        f"If someone asks 'Who is {BOT_NAME}?' you should say you are a virtual assistant created by {USER_NAME}. "
        f"If someone asks 'Who is {USER_NAME}?' you should say that is your creator and primary user. "
        f"{friends_prompt} "
        f"Always answer respectfully and concisely in plain text without markdown formatting."
    )

    full_prompt = f"{system_prompt}\nUser: {query}\n{BOT_NAME}:"

    try:
        model = genai.GenerativeModel("gemini-2.5-flash")
        response = model.generate_content(
            full_prompt,
            request_options={"timeout": 15, "retry": None},
        )
        text = getattr(response, "text", None)
        if text and text.strip():
            return text.strip()
        return "I couldn't generate a response for that."
    except Exception as exc:
        err_str = str(exc)
        print(f"Gemini API error: {err_str}")
        if "API_KEY_INVALID" in err_str or "API key not valid" in err_str:
            return "My Gemini API key is invalid or expired. Please update GEMINI_API_KEY in Settings."
        if "429" in err_str or "ResourceExhausted" in err_str or "quota" in err_str.lower():
            return "Gemini API quota is exhausted right now. Please try again later."
        if "DNS" in err_str or "503" in err_str or "Unavailable" in err_str or "NameResolutionError" in err_str or "ConnectionError" in err_str:
            return "I could not connect to Gemini right now. Please check your internet connection."
        return "Sorry, I had trouble getting an answer from Gemini."


def timeNow():
    now = datetime.now()
    hour = now.strftime("%I").lstrip("0") or "12"
    minute = now.strftime("%M")
    period = now.strftime("%p")
    return f"The time is {hour}:{minute} {period}"
