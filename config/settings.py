# config/settings.py
# ============================================================
# JARVIS CONFIGURATION SETTINGS
# All tweakable parameters in one place
# ============================================================

import os
from pathlib import Path
from dotenv import load_dotenv

# Load secret keys from .env file
load_dotenv()

# ─────────────────────────────────────────
# DIRECTORY PATHS
# ─────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent  # Root JARVIS folder
MODELS_DIR = BASE_DIR / "models"
LOGS_DIR = BASE_DIR / "logs"

# ─────────────────────────────────────────
# API KEYS (loaded from .env file)
# ─────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# ─────────────────────────────────────────
# WAKE WORD SETTINGS
# ─────────────────────────────────────────
WAKE_WORDS = ["jarvis", "hey jarvis", "okay jarvis"]
WAKE_WORD_SENSITIVITY = 0.5          # 0.0 (strict) to 1.0 (loose)
WAKE_WORD_SAMPLE_RATE = 16000        # Hz - standard for speech recognition

# ─────────────────────────────────────────
# AUDIO CAPTURE SETTINGS
# ─────────────────────────────────────────
AUDIO_SAMPLE_RATE = 16000            # Hz
AUDIO_CHANNELS = 1                   # Mono
AUDIO_CHUNK_SIZE = 1024              # Frames per buffer
AUDIO_FORMAT = "int16"               # 16-bit audio
SILENCE_THRESHOLD = 200              # Energy level below this = silence
SILENCE_DURATION = 2.0               # Seconds of silence = end of command
MAX_RECORDING_DURATION = 15          # Max seconds to record a command

# ─────────────────────────────────────────
# STT (SPEECH-TO-TEXT) SETTINGS
# ─────────────────────────────────────────
STT_ENGINE = "whisper"               # Options: "whisper", "vosk"
WHISPER_MODEL_SIZE = "base"          # tiny, base, small, medium, large
                                     # "base" is best balance for beginners
                                     # tiny=fast/less accurate, large=slow/very accurate
WHISPER_LANGUAGE = "en"              # Language code
VOSK_MODEL_PATH = str(MODELS_DIR / "vosk-model-small-en-us-0.15")

# ─────────────────────────────────────────
# LLM (BRAIN) SETTINGS
# ─────────────────────────────────────────
LLM_PROVIDER = "groq"                # Options: "groq", "ollama"
GROQ_MODEL = "llama-3.3-70b-versatile"  # Fast and capable, free on Groq
OLLAMA_MODEL = "llama3.2"            # For offline use
OLLAMA_BASE_URL = "http://localhost:11434"
LLM_MAX_TOKENS = 120                 # Keep responses concise for voice
LLM_TEMPERATURE = 0.7                # 0=robotic, 1=creative. 0.7 is balanced
MAX_CONVERSATION_HISTORY = 10        # Number of previous messages to remember

# ─────────────────────────────────────────
# TTS (TEXT-TO-SPEECH) SETTINGS
# ─────────────────────────────────────────
TTS_ENGINE = "pyttsx3"               # Options: "pyttsx3", "kokoro"
PYTTSX3_RATE = 175                   # Words per minute (default ~200)
PYTTSX3_VOLUME = 0.9                 # 0.0 to 1.0
# British voice - will try to auto-detect, fallback to default
PYTTSX3_PREFERRED_VOICE_KEYWORDS = ["zira", "hazel", "george", "british", "uk"]

# ─────────────────────────────────────────
# SYSTEM EXECUTOR SETTINGS
# ─────────────────────────────────────────
# Apps JARVIS is allowed to open (add your own!)
ALLOWED_APPLICATIONS = {
    # ── Desktop Applications ──
    "chrome":        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "notepad":       "notepad.exe",
    "calculator":    "calc.exe",
    "explorer":      "explorer.exe",
    "terminal":      "wt.exe",
    "cmd":           "cmd.exe",

    # ── These open websites in Chrome ──
    # Format: special prefix "url:" tells executor to open in browser
    "youtube":       "url:https://www.youtube.com",
    "youtube music": "url:https://music.youtube.com",
    "spotify web":   "url:https://open.spotify.com",
    "gmail":         "url:https://mail.google.com",
    "google":        "url:https://www.google.com",
    "github":        "url:https://www.github.com",
    "netflix":       "url:https://www.netflix.com",
    "maps":          "url:https://maps.google.com",
    "google maps":   "url:https://maps.google.com",
    "whatsapp":      "url:https://web.whatsapp.com",
    "instagram":     "url:https://www.instagram.com",
    "twitter":       "url:https://www.twitter.com",
    "reddit":        "url:https://www.reddit.com",

    # ── IDEs and Dev Tools ──
    "code":          r"C:\Users\mannr\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "vs code":       r"C:\Users\mannr\AppData\Local\Programs\Microsoft VS Code\Code.exe",

    # ── Media ──
    "spotify":       r"C:\Users\mannr\AppData\Roaming\Spotify\Spotify.exe",
}

# ─────────────────────────────────────────
# LOGGING SETTINGS
# ─────────────────────────────────────────
LOG_LEVEL = "INFO"                   # DEBUG, INFO, WARNING, ERROR
LOG_FILE = str(LOGS_DIR / "jarvis.log")
LOG_TO_CONSOLE = True

# ─────────────────────────────────────────
# DISPLAY SETTINGS
# ─────────────────────────────────────────
SHOW_TRANSCRIPTION = True            # Print what you said
SHOW_LLM_RESPONSE = True            # Print JARVIS's response
SHOW_STATUS_UPDATES = True          # Print module status messages