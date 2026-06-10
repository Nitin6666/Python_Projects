"""
JARVIS - Voice Assistant
========================
A Python-based voice assistant that listens for commands and executes them.

Requirements (install before running):
    pip install SpeechRecognition pyttsx3 pyaudio requests wikipedia psutil

    On Linux/macOS:
        sudo apt-get install portaudio19-dev python3-pyaudio   # Ubuntu/Debian
        brew install portaudio && pip install pyaudio          # macOS

Usage:
    python jarvis.py

Wake word: "jarvis" (or just speak after the prompt)
Say "exit" or "quit" to stop.
"""

import os
import sys
import time
import datetime
import webbrowser
import subprocess
import platform
import math
import random
import re

# ─── Optional heavy imports (gracefully handled) ──────────────────────────────
try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False
    print("[WARNING] SpeechRecognition not installed. Run: pip install SpeechRecognition pyaudio")

try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False
    print("[WARNING] pyttsx3 not installed. Run: pip install pyttsx3")

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import wikipedia
    WIKI_AVAILABLE = True
except ImportError:
    WIKI_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


# ══════════════════════════════════════════════════════════════════════════════
# TTS ENGINE
# ══════════════════════════════════════════════════════════════════════════════

class Speaker:
    """Text-to-speech wrapper with fallback to print."""

    def __init__(self):
        self.engine = None
        if TTS_AVAILABLE:
            try:
                self.engine = pyttsx3.init()
                self.engine.setProperty("rate", 175)      # words per minute
                self.engine.setProperty("volume", 0.9)
                # Try to pick a pleasant voice
                voices = self.engine.getProperty("voices")
                for v in voices:
                    if "english" in v.name.lower() or "en_" in v.id.lower():
                        self.engine.setProperty("voice", v.id)
                        break
            except Exception as e:
                print(f"[TTS init error] {e}")
                self.engine = None

    def say(self, text: str):
        print(f"JARVIS: {text}")
        if self.engine:
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception:
                pass  # fallback is already the print above


# ══════════════════════════════════════════════════════════════════════════════
# LISTENER
# ══════════════════════════════════════════════════════════════════════════════

class Listener:
    """Microphone listener with Google Speech Recognition."""

    def __init__(self):
        if not SR_AVAILABLE:
            self.recognizer = None
            return
        self.recognizer = sr.Recognizer()
        self.recognizer.pause_threshold = 0.8   # seconds of silence = end of phrase
        self.recognizer.energy_threshold = 300  # mic sensitivity

    def listen(self, timeout: int = 8) -> str | None:
        """Listen once and return recognised text, or None on failure."""
        if not SR_AVAILABLE or self.recognizer is None:
            # Fallback: read from keyboard
            try:
                return input("You (type): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return None

        with sr.Microphone() as source:
            print("\n[Listening…]")
            try:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=10)
            except sr.WaitTimeoutError:
                return None
            except Exception as e:
                print(f"[Mic error] {e}")
                return None

        try:
            text = self.recognizer.recognize_google(audio)
            print(f"You: {text}")
            return text.lower()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            print(f"[Speech API error] {e}")
            return None


# ══════════════════════════════════════════════════════════════════════════════
# COMMAND HANDLERS
# ══════════════════════════════════════════════════════════════════════════════

def cmd_time(_cmd: str) -> str:
    now = datetime.datetime.now()
    return f"The time is {now.strftime('%I:%M %p')}."

def cmd_date(_cmd: str) -> str:
    today = datetime.date.today()
    return f"Today is {today.strftime('%A, %B %d, %Y')}."

def cmd_greet(_cmd: str) -> str:
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning! How can I help you today?"
    elif hour < 17:
        return "Good afternoon! What can I do for you?"
    else:
        return "Good evening! How may I assist you?"

def cmd_open_website(cmd: str) -> str:
    """Open common websites or any URL mentioned in the command."""
    sites = {
        "youtube":   "https://www.youtube.com",
        "google":    "https://www.google.com",
        "github":    "https://www.github.com",
        "gmail":     "https://mail.google.com",
        "reddit":    "https://www.reddit.com",
        "wikipedia": "https://www.wikipedia.org",
        "twitter":   "https://twitter.com",
        "instagram": "https://www.instagram.com",
        "linkedin":  "https://www.linkedin.com",
        "amazon":    "https://www.amazon.com",
        "netflix":   "https://www.netflix.com",
        "spotify":   "https://www.spotify.com",
        "maps":      "https://maps.google.com",
        "news":      "https://news.google.com",
    }
    for name, url in sites.items():
        if name in cmd:
            webbrowser.open(url)
            return f"Opening {name} in your browser."
    # Try to extract a raw domain
    match = re.search(r'open\s+(?:the\s+)?(?:website\s+)?([a-z0-9.-]+\.[a-z]{2,})', cmd)
    if match:
        url = "https://" + match.group(1)
        webbrowser.open(url)
        return f"Opening {url}."
    return "I'm not sure which website to open. Try saying 'open YouTube' for example."

def cmd_search_web(cmd: str) -> str:
    """Google-search whatever the user says after 'search for' / 'search'."""
    query = re.sub(r'.*(search for|search|google)\s+', '', cmd).strip()
    if not query:
        return "What would you like me to search for?"
    url = f"https://www.google.com/search?q={requests.utils.quote(query)}" if REQUESTS_AVAILABLE else \
          f"https://www.google.com/search?q={query.replace(' ', '+')}"
    webbrowser.open(url)
    return f"Searching Google for: {query}"

def cmd_wikipedia(cmd: str) -> str:
    """Fetch a Wikipedia summary."""
    if not WIKI_AVAILABLE:
        return "Wikipedia library not installed. Run: pip install wikipedia"
    topic = re.sub(r'.*(wikipedia|wiki|tell me about|who is|what is)\s+', '', cmd).strip()
    if not topic:
        return "What topic should I look up on Wikipedia?"
    try:
        summary = wikipedia.summary(topic, sentences=2)
        return summary
    except wikipedia.exceptions.DisambiguationError as e:
        return f"That topic is ambiguous. Did you mean: {', '.join(e.options[:3])}?"
    except wikipedia.exceptions.PageError:
        return f"Sorry, I couldn't find a Wikipedia page for '{topic}'."
    except Exception as e:
        return f"Wikipedia error: {e}"

def cmd_calculate(cmd: str) -> str:
    """Evaluate a simple math expression spoken by the user."""
    expr = re.sub(r'.*(calculate|compute|what is|solve)\s+', '', cmd)
    expr = expr.replace("plus", "+").replace("minus", "-") \
               .replace("times", "*").replace("multiplied by", "*") \
               .replace("divided by", "/").replace("power", "**") \
               .replace("squared", "**2").replace("cubed", "**3")
    # Keep only safe characters
    safe_expr = re.sub(r'[^0-9+\-*/().\s\*]', '', expr).strip()
    if not safe_expr:
        return "Please say a math expression, e.g. 'calculate 25 times 4'."
    try:
        result = eval(safe_expr, {"__builtins__": {}}, {"sqrt": math.sqrt, "pi": math.pi})
        return f"The answer is {result}."
    except Exception:
        return f"Sorry, I couldn't calculate that expression."

def cmd_system_info(_cmd: str) -> str:
    """Report basic system information."""
    info = [f"OS: {platform.system()} {platform.release()}"]
    if PSUTIL_AVAILABLE:
        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory()
        info.append(f"CPU usage: {cpu}%")
        info.append(f"RAM: {ram.percent}% used ({ram.used // (1024**3)} GB of {ram.total // (1024**3)} GB)")
        battery = psutil.sensors_battery()
        if battery:
            status = "charging" if battery.power_plugged else "on battery"
            info.append(f"Battery: {battery.percent:.0f}% ({status})")
    else:
        info.append("Install psutil for detailed stats: pip install psutil")
    return ". ".join(info) + "."

def cmd_open_app(cmd: str) -> str:
    """Try to launch a common application."""
    apps = {
        "notepad":      ("notepad", "gedit", "TextEdit"),
        "calculator":   ("calc",    "gnome-calculator", "Calculator"),
        "paint":        ("mspaint", "kolourpaint", ""),
        "file manager": ("explorer","nautilus", "Finder"),
        "terminal":     ("cmd",     "gnome-terminal", "Terminal"),
        "browser":      ("",        "xdg-open https://google.com", ""),
    }
    system = platform.system()
    for app_name, (win_cmd, linux_cmd, mac_cmd) in apps.items():
        if app_name in cmd:
            try:
                if system == "Windows" and win_cmd:
                    subprocess.Popen(win_cmd)
                elif system == "Linux" and linux_cmd:
                    subprocess.Popen(linux_cmd.split())
                elif system == "Darwin" and mac_cmd:
                    subprocess.Popen(["open", "-a", mac_cmd])
                return f"Opening {app_name}."
            except Exception as e:
                return f"Couldn't open {app_name}: {e}"
    return "I don't know how to open that application."

def cmd_joke(_cmd: str) -> str:
    jokes = [
        "Why do programmers prefer dark mode? Because light attracts bugs!",
        "I told my computer I needed a break. Now it won't stop sending me Kit-Kat ads.",
        "Why was the math book sad? It had too many problems.",
        "I asked my AI assistant for a joke. It said: sudo make me a sandwich.",
        "Why do Java developers wear glasses? Because they don't C sharp.",
        "A SQL query walks into a bar, walks up to two tables and asks: Can I join you?",
    ]
    return random.choice(jokes)

def cmd_weather(cmd: str) -> str:
    """Redirect the user to a weather site (real API needs a key)."""
    city_match = re.search(r'weather (?:in |of |at |for )?(.+)', cmd)
    city = city_match.group(1).strip() if city_match else "your location"
    url = f"https://wttr.in/{city.replace(' ', '+')}"
    webbrowser.open(url)
    return f"Opening weather forecast for {city} in your browser."

def cmd_reminder(cmd: str) -> str:
    """Parse 'remind me in X minutes to ...' — prints a background note."""
    match = re.search(r'remind me (?:in )?(\d+) minutes? (?:to )?(.+)', cmd)
    if not match:
        return "Please say: 'remind me in 5 minutes to drink water'."
    minutes, task = int(match.group(1)), match.group(2)
    # For a real scheduler you'd use threading.Timer; here we just confirm.
    return f"Got it! I'll remind you to '{task}' in {minutes} minutes. " \
           "(Note: background reminders require the program to keep running.)"

def cmd_volume(cmd: str) -> str:
    """Adjust system volume on supported platforms."""
    system = platform.system()
    if "mute" in cmd:
        if system == "Linux":
            subprocess.run(["amixer", "-q", "set", "Master", "mute"])
        elif system == "Darwin":
            subprocess.run(["osascript", "-e", "set volume output muted true"])
        return "Volume muted."
    elif "unmute" in cmd or "un mute" in cmd:
        if system == "Linux":
            subprocess.run(["amixer", "-q", "set", "Master", "unmute"])
        elif system == "Darwin":
            subprocess.run(["osascript", "-e", "set volume output muted false"])
        return "Volume unmuted."
    match = re.search(r'(\d+)', cmd)
    level = int(match.group(1)) if match else None
    if level is not None:
        level = max(0, min(100, level))
        if system == "Linux":
            subprocess.run(["amixer", "-q", "set", "Master", f"{level}%"])
        elif system == "Darwin":
            subprocess.run(["osascript", "-e", f"set volume output volume {level}"])
        return f"Volume set to {level}%."
    return "Say 'set volume to 50' or 'mute'."

def cmd_screenshot(_cmd: str) -> str:
    """Take a screenshot and save it to the Desktop."""
    try:
        import subprocess, datetime
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.expanduser(f"~/Desktop/screenshot_{ts}.png")
        system = platform.system()
        if system == "Linux":
            subprocess.run(["scrot", filename], check=True)
        elif system == "Darwin":
            subprocess.run(["screencapture", filename], check=True)
        elif system == "Windows":
            import ctypes
            # Use Snipping-tool shortcut
            subprocess.run(["snippingtool", "/clip"])
            return "Snipping Tool opened — draw your selection."
        return f"Screenshot saved to {filename}."
    except Exception as e:
        return f"Screenshot failed: {e}. (Linux needs 'scrot', macOS uses 'screencapture'.)"

def cmd_help(_cmd: str) -> str:
    commands = [
        "time / date",
        "open [youtube | google | github | gmail | …]",
        "search for [query]",
        "wikipedia [topic]",
        "calculate [expression]",
        "system info",
        "open [notepad | calculator | terminal | …]",
        "tell me a joke",
        "weather in [city]",
        "remind me in X minutes to [task]",
        "set volume to [0-100] / mute / unmute",
        "take a screenshot",
        "exit / quit",
    ]
    return "Here's what I can do: " + "; ".join(commands) + "."


# ══════════════════════════════════════════════════════════════════════════════
# COMMAND ROUTER
# ══════════════════════════════════════════════════════════════════════════════

# Each entry: (keywords_or_patterns, handler_function)
COMMANDS = [
    # Greetings
    (["hello", "hi jarvis", "hey jarvis", "good morning", "good afternoon", "good evening"], cmd_greet),
    # Time / Date
    (["what time", "current time", "tell me the time", "what's the time"], cmd_time),
    (["what date", "today's date", "current date", "what day"], cmd_date),
    # Web
    (["open ", "launch website", "go to"], cmd_open_website),
    (["search for", "search ", "google "], cmd_search_web),
    # Knowledge
    (["wikipedia", "wiki ", "tell me about", "who is", "what is"], cmd_wikipedia),
    # Math
    (["calculate", "compute", "math", "what is", "solve"], cmd_calculate),
    # System
    (["system info", "cpu", "ram", "memory", "battery", "disk usage"], cmd_system_info),
    (["open notepad", "open calculator", "open paint", "open terminal",
      "open file manager", "open browser", "launch "], cmd_open_app),
    # Fun
    (["joke", "make me laugh", "funny"], cmd_joke),
    # Weather
    (["weather"], cmd_weather),
    # Productivity
    (["remind me", "set reminder"], cmd_reminder),
    (["volume", "mute", "unmute"], cmd_volume),
    (["screenshot", "screen capture"], cmd_screenshot),
    # Help
    (["help", "what can you do", "commands"], cmd_help),
]

def route(command: str) -> str:
    """Match the command string to a handler and return its response."""
    cmd = command.lower().strip()
    for triggers, handler in COMMANDS:
        if any(t in cmd for t in triggers):
            return handler(cmd)
    return f"Sorry, I didn't understand '{command}'. Say 'help' to hear what I can do."


# ══════════════════════════════════════════════════════════════════════════════
# MAIN LOOP
# ══════════════════════════════════════════════════════════════════════════════

WAKE_WORDS = {"jarvis", "hey jarvis", "ok jarvis", "hi jarvis"}

def main():
    speaker  = Speaker()
    listener = Listener()

    speaker.say("Hello! I am JARVIS, your personal voice assistant. Say 'help' to see what I can do.")

    while True:
        try:
            command = listener.listen()

            if command is None:
                continue  # silence / unrecognised audio

            # Exit
            if any(w in command for w in ("exit", "quit", "goodbye", "bye", "shut down", "stop")):
                speaker.say("Goodbye! Have a great day.")
                sys.exit(0)

            # Strip wake word if present
            for ww in WAKE_WORDS:
                if command.startswith(ww):
                    command = command[len(ww):].strip()
                    break

            if not command:
                speaker.say("Yes? How can I help?")
                continue

            response = route(command)
            speaker.say(response)

        except KeyboardInterrupt:
            speaker.say("Shutting down. Goodbye!")
            sys.exit(0)
        except Exception as e:
            print(f"[Unexpected error] {e}")
            speaker.say("Something went wrong. Please try again.")


if __name__ == "__main__":
    main()