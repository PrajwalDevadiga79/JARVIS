import queue
import re
import threading

import eel
import gevent


_tts_queue = queue.Queue()
_tts_worker_started = False
_tts_worker_lock = threading.Lock()


def _init_tts_engine():
    import pyttsx3

    engine = pyttsx3.init("sapi5")
    voices = engine.getProperty("voices")
    if voices and len(voices) > 1:
        engine.setProperty("voice", voices[1].id)
    elif voices:
        engine.setProperty("voice", voices[0].id)
    engine.setProperty("rate", 170)
    return engine


def _tts_worker_loop():
    try:
        import pythoncom
        pythoncom.CoInitialize()
    except Exception:
        pythoncom = None

    engine = None
    while True:
        text, done_event = _tts_queue.get()
        try:
            if not text:
                continue
            if engine is None:
                try:
                    engine = _init_tts_engine()
                except Exception as exc:
                    print(f"[TTS] pyttsx3 init unavailable: {exc}")
                    engine = False
            if engine:
                try:
                    engine.say(text)
                    engine.runAndWait()
                except Exception as exc:
                    print(f"[TTS] pyttsx3 playback error: {exc}")
                    engine = None
            elif engine is False:
                # Fallback direct SAPI call without GetVoices() if available
                try:
                    import comtypes.client
                    voice = comtypes.client.CreateObject("SAPI.SPVoice")
                    voice.Speak(text)
                except Exception:
                    pass
        finally:
            done_event.set()
            _tts_queue.task_done()


def _ensure_tts_worker():
    global _tts_worker_started
    with _tts_worker_lock:
        if not _tts_worker_started:
            thread = threading.Thread(target=_tts_worker_loop, daemon=True, name="JarvisTTS")
            thread.start()
            _tts_worker_started = True


def _clean_for_speech(text):
    cleaned = re.sub(r"[*_`#]+", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


@eel.expose
def speak(text, show_siri=True, log_chat=True):
    text = str(text).strip()
    if not text:
        return

    if log_chat:
        try:
            eel.receiverText(text)
        except Exception:
            pass

    if show_siri:
        try:
            eel.DisplayMessage(text)
        except Exception:
            pass

    try:
        eel.sleep(0.01)
    except Exception:
        pass

    spoken_text = _clean_for_speech(text)
    if not spoken_text:
        return

    _ensure_tts_worker()
    done_event = threading.Event()
    _tts_queue.put((spoken_text, done_event))
    while not done_event.is_set():
        try:
            eel.sleep(0.02)
        except Exception:
            done_event.wait(0.05)


def _capture_microphone_audio():
    import speech_recognition as sr

    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print("Listening...")
            recognizer.pause_threshold = 1
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
        return recognizer, audio, None
    except sr.WaitTimeoutError:
        return recognizer, None, "timeout"
    except OSError as exc:
        print(f"Microphone unavailable: {exc}")
        return recognizer, None, "no_mic"
    except Exception as exc:
        print(f"Microphone capture error: {exc}")
        return recognizer, None, "error"


def _recognize_speech(recognizer, audio):
    try:
        query = recognizer.recognize_google(audio, language="en-in")
        print(f"User said: {query}\n")
        return query.strip()
    except Exception as exc:
        print(f"Speech recognition failed: {exc}")
        return None


@eel.expose
def takeCommand(prompt_message="Listening..."):
    try:
        eel.DisplayMessage(prompt_message)
        eel.sleep(0.01)
    except Exception:
        pass

    recognizer, audio, err = gevent.get_hub().threadpool.spawn(_capture_microphone_audio).get()
    if audio is None:
        if err == "no_mic":
            print("No working microphone detected.")
        elif err == "timeout":
            print("Listening timed out.")
        return None

    try:
        print("Recognizing...")
        eel.DisplayMessage("Recognizing...")
        eel.sleep(0.01)
    except Exception:
        pass

    query = gevent.get_hub().threadpool.spawn(_recognize_speech, recognizer, audio).get()
    if not query:
        print("Say that again please...")
        return None

    try:
        eel.DisplayMessage(query)
        eel.sleep(0.01)
    except Exception:
        pass

    return query


def _extract_inline_message(query_lower, original_query):
    match = re.search(r"\bsaying\s+(.+)$", original_query, re.IGNORECASE)
    if match:
        candidate = match.group(1).strip()
        if candidate:
            return candidate
    return None


@eel.expose
def takeAllCommands(message=None):
    try:
        if message is None:
            query = takeCommand()
            if not query:
                speak("Sorry, I didn't catch that. Please try again.")
                return
            eel.senderText(query)
        else:
            query = str(message).strip()
            if not query:
                return
            print(f"Message received: {query}")
            eel.senderText(query)

        query_lower = query.lower().strip()

        if re.search(r"\bopen\b", query_lower):
            from backend.feature import openCommand
            openCommand(query_lower)

        elif any(phrase in query_lower for phrase in ("send message", "video call", "voice call", "call")):
            from backend.feature import findContact, whatsApp

            phone, name = findContact(query_lower)
            if phone and name:
                if "send message" in query_lower:
                    flag = "message"
                    msg_text = _extract_inline_message(query_lower, query)
                    if not msg_text:
                        speak("What message to send?")
                        msg_text = takeCommand("Listening for message...")
                    if not msg_text:
                        speak("Message cancelled because nothing was heard.")
                        return
                elif "video call" in query_lower:
                    flag = "video"
                    msg_text = ""
                else:
                    flag = "call"
                    msg_text = ""

                whatsApp(phone, msg_text, flag, name)

        elif "on youtube" in query_lower:
            from backend.feature import youtube
            youtube(query_lower)

        elif (
            any(
                phrase in query_lower
                for phrase in ("time now", "current time", "what is the time", "what's the time", "tell me the time")
            )
            or query_lower == "time"
        ):
            from backend.feature import timeNow
            current_time = timeNow()
            speak(current_time)

        else:
            from backend.feature import chat_with_bot
            response = gevent.get_hub().threadpool.spawn(chat_with_bot, query).get()
            speak(response)

    except Exception as exc:
        print(f"An error occurred: {exc}")
        speak("Sorry, something went wrong.")
    finally:
        try:
            eel.ShowHood()
        except Exception:
            pass
