# core/llm_brain.py
# ============================================================
# LLM BRAIN — COMPLETE FINAL VERSION
# Includes:
#   - Groq API connection
#   - Full intent detection
#   - Compound command handling
#   - Synonym mapping
#   - Secondary datetime upgrade
#   - Conversation history
# ============================================================

import logging
import os
import sys
from typing import Optional, List, Dict, Tuple

logger = logging.getLogger(__name__)

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import (
    LLM_PROVIDER,
    GROQ_API_KEY,
    GROQ_MODEL,
    LLM_MAX_TOKENS,
    LLM_TEMPERATURE,
    MAX_CONVERSATION_HISTORY,
    SHOW_LLM_RESPONSE,
)
from config.personality import JARVIS_SYSTEM_PROMPT


class LLMBrain:
    """
    The Brain of J.A.R.V.I.S.

    Responsibilities:
    1. Connect to Groq LLM API
    2. Detect user intent from transcribed speech
    3. Handle compound commands ("open X and search Y")
    4. Map synonyms to known app names
    5. Upgrade ambiguous intents via secondary check
    6. Maintain conversation history for context
    7. Return (intent, response, params) to main.py
    """

    def __init__(self):
        """Initialize the LLM brain and establish Groq connection."""
        self.provider = LLM_PROVIDER
        self.client   = None
        self.model    = GROQ_MODEL
        self.conversation_history: List[Dict[str, str]] = []

        self._setup_groq()
        logger.info(f"LLMBrain initialized with provider: {self.provider}")

    # ══════════════════════════════════════════════════════════════
    # SECTION 1 — SETUP
    # ══════════════════════════════════════════════════════════════

    def _setup_groq(self):
        """
        Connect to the Groq API and verify the connection.

        Groq is free and extremely fast.
        Get your key at: https://console.groq.com

        Add to your .env file:
            GROQ_API_KEY=gsk_your_key_here
        """
        try:
            from groq import Groq

            if not GROQ_API_KEY:
                raise ValueError(
                    "GROQ_API_KEY not found in .env file!\n"
                    "1. Sign up at https://console.groq.com (free)\n"
                    "2. Create an API key\n"
                    "3. Add to .env:  GROQ_API_KEY=gsk_your_key_here"
                )

            self.client = Groq(api_key=GROQ_API_KEY)

            # Verify the connection works before declaring success
            logger.info("Testing Groq API connection...")
            test_response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a test assistant."},
                    {"role": "user",   "content": "Reply with one word: online"},
                ],
                max_tokens=5,
                temperature=0.0,
            )
            reply = test_response.choices[0].message.content.strip()
            logger.info(f"✓ Groq API connected successfully")

        except ImportError:
            logger.error(
                "Groq library not installed!\n"
                "Run: pip install groq"
            )
            raise

        except Exception as e:
            logger.error(f"Groq setup failed: {e}")
            raise

    # ══════════════════════════════════════════════════════════════
    # SECTION 2 — API CALL
    # ══════════════════════════════════════════════════════════════

    def _call_groq(
        self,
        user_message: str,
        include_history: bool = True
    ) -> Optional[str]:
        """
        Send a message to Groq and receive a response.

        Builds the full message list:
        [system prompt] + [conversation history] + [current message]

        Args:
            user_message:    The user's transcribed command
            include_history: Whether to include previous exchanges

        Returns:
            Response text string, or None if the API call failed
        """
        try:
            # Always start with the JARVIS system prompt
            messages = [
                {"role": "system", "content": JARVIS_SYSTEM_PROMPT}
            ]

            # Add recent conversation history for context awareness
            if include_history and self.conversation_history:
                recent = self.conversation_history[-MAX_CONVERSATION_HISTORY:]
                messages.extend(recent)

            # Add the current user message
            messages.append({"role": "user", "content": user_message})

            # Make the API call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=LLM_MAX_TOKENS,
                temperature=LLM_TEMPERATURE,
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            logger.error(f"Groq API call failed: {e}")
            return None

    # ══════════════════════════════════════════════════════════════
    # SECTION 3 — INTENT DETECTION
    # ══════════════════════════════════════════════════════════════

    def detect_intent(self, text: str) -> Tuple[str, Dict]:
        """
        Analyze transcribed speech to determine the user's intent.

        Checks in this order:
        1. Compound commands  (open X AND search Y)
        2. Open application   (launch apps or websites)
        3. Date / Time        (what time / what date)
        4. System info        (CPU, RAM, disk, battery)
        5. Web search         (search for X)
        6. Volume control     (volume up/down/mute)
        7. Shutdown JARVIS    (goodbye, power off)
        8. Conversation       (everything else → LLM)

        Args:
            text: The transcribed user command

        Returns:
            Tuple of (intent_name: str, parameters: dict)
        """
        text_lower = text.lower().strip()

        # ── Synonym Map ───────────────────────────────────────────
        # Maps what users commonly say → actual app name in settings
        synonym_map = {
            # Notepad synonyms
            "notebook":       "notepad",
            "text editor":    "notepad",
            "text file":      "notepad",

            # Chrome synonyms
            "browser":        "chrome",
            "internet":       "chrome",
            "web":            "chrome",
            "web browser":    "chrome",
            "google chrome":  "chrome",

            # YouTube Music synonyms
            "music":          "youtube music",
            "songs":          "youtube music",
            "yt music":       "youtube music",
            "youtube songs":  "youtube music",

            # YouTube synonyms
            "yt":             "youtube",
            "videos":         "youtube",

            # File Explorer synonyms
            "file manager":   "explorer",
            "files":          "explorer",
            "file explorer":  "explorer",
            "my files":       "explorer",
            "this pc":        "explorer",

            # Calculator synonyms
            "calc":           "calculator",
            "math":           "calculator",

            # VS Code synonyms
            "vs code":        "code",
            "visual studio":  "code",
            "vscode":         "code",
            "editor":         "code",
            "coding":         "code",

            # Spotify synonyms
            "spotify music":  "spotify",

            # Gmail synonyms
            "mail":           "gmail",
            "email":          "gmail",
            "my email":       "gmail",
            "inbox":          "gmail",

            # WhatsApp synonyms
            "chat":           "whatsapp",
            "messages":       "whatsapp",

            # Maps synonyms
            "maps":           "google maps",
            "navigation":     "google maps",
            "directions":     "google maps",

            # Terminal synonyms
            "command prompt": "cmd",
            "command line":   "cmd",
            "console":        "cmd",
            "powershell":     "terminal",
            "shell":          "terminal",
        }

         # ── 1. Compound Command Detection ─────────────────────────

        # Pattern A: "open X and search for Y"
        search_connectors = [
            " and search for ",
            " and search ",
            " and look up ",
            " and find ",
            " then search for ",
            " then search ",
            " then look up ",
        ]

        for connector in search_connectors:
            if connector in text_lower:
                parts        = text_lower.split(connector, 1)
                search_query = parts[1].strip().rstrip("?.!,").strip()
                first_part   = parts[0].strip()

                has_open_verb = any(
                    verb in first_part
                    for verb in ["open", "launch", "start", "run"]
                )

                if has_open_verb and search_query:
                    logger.info(
                        f"Compound command — search: '{search_query}'"
                    )
                    return "web_search", {"query": search_query}

        # Pattern B: "open YouTube Music and play X"
        # Opens YouTube Music with direct song search
        play_connectors = [
            " and play ",
            " and play the song ",
            " and play song ",
            " then play ",
            " and start playing ",
            " play the song ",
            " play song ",
        ]

        for connector in play_connectors:
            if connector in text_lower:
                parts      = text_lower.split(connector, 1)
                song_query = parts[1].strip().rstrip("?.!,").strip()
                first_part = parts[0].strip()

                # Check if first part mentions a music app
                music_apps = [
                    "youtube music", "spotify", "music",
                    "youtube", "songs"
                ]
                mentions_music = any(
                    app in first_part
                    for app in music_apps
                )

                if mentions_music and song_query:
                    # Build a YouTube Music search URL for the song
                    import urllib.parse
                    encoded_song  = urllib.parse.quote(song_query)
                    search_url    = (
                        f"https://music.youtube.com/search?q={encoded_song}"
                    )
                    logger.info(
                        f"Music play command — song: '{song_query}'"
                    )
                    return "open_url", {
                        "url":     search_url,
                        "app_name": f"YouTube Music search for {song_query}",
                    }

        # ── 2. Open Application Detection ─────────────────────────
        # All the ways a user might ask to open something
        open_patterns = [
            "open ",
            "launch ",
            "start ",
            "run ",
            "can you open ",
            "please open ",
            "could you open ",
            "can you launch ",
            "please launch ",
            "could you launch ",
            "can you start ",
            "please start ",
            "go ahead and open ",
            "i want to open ",
            "would you open ",
            "i need you to open ",
            "could you please open ",
            "would you please open ",
        ]

        for pattern in open_patterns:
            if text_lower.startswith(pattern) or f" {pattern.strip()} " in f" {text_lower} ":
                # Find where the app name starts
                idx = text_lower.find(pattern) + len(pattern)
                app_name = text_lower[idx:].strip()

                # ── Clean trailing punctuation ──
                app_name = app_name.rstrip("?.!,").strip()

                # ── Remove trailing filler phrases ──
                filler_endings = [
                    " for me", " please", " now", " up",
                    " right now", " quickly", " immediately",
                    " for me please",
                ]
                for filler in filler_endings:
                    if app_name.endswith(filler):
                        app_name = app_name[: -len(filler)].strip()

                # ── Remove leading articles ──
                for article in ["a ", "an ", "the ", "my "]:
                    if app_name.startswith(article):
                        app_name = app_name[len(article):].strip()

                # ── Apply synonym mapping ──
                if app_name in synonym_map:
                    original  = app_name
                    app_name  = synonym_map[app_name]
                    logger.info(f"Synonym mapped: '{original}' → '{app_name}'")

                if app_name and len(app_name) >= 2:
                    logger.info(f"App launch detected: '{app_name}'")
                    return "open_app", {"app_name": app_name}

        # ── 3. Date / Time Detection ──────────────────────────────
        # Specific phrases only — avoids false triggers from
        # "today's match", "what time did X happen", etc.
        datetime_phrases = [
            # Time
            "what time is it",
            "what's the time",
            "what is the time",
            "current time",
            "tell me the time",
            "time right now",
            "time is it",
            "what time",
            "the time now",
            "time now",
            "what is time",
            "whats the time",
            # Date
            "what is today's date",
            "what's today's date",
            "what is the date",
            "what's the date",
            "today's date",
            "current date",
            "what date is it",
            "date today",
            "the date today",
            "what is the date today",
            "whats the date",
            # Day
            "what day is it",
            "what day is today",
            "which day is today",
            "what day today",
            "which day",
            # Year
            "what year is it",
            "which year is it",
            # Combined
            "day and time",
            "date and time",
            "time and date",
        ]

        if any(phrase in text_lower for phrase in datetime_phrases):
            return "get_datetime", {}

        # ── 4. System Information Detection ───────────────────────
        system_keywords = [
            "cpu usage",
            "cpu",
            "ram usage",
            "ram",
            "memory usage",
            "memory",
            "disk space",
            "disk usage",
            "disk",
            "battery level",
            "battery",
            "system status",
            "system info",
            "system information",
            "system performance",
            "performance",
            "how is the system",
            "system report",
            "computer performance",
        ]

        if any(kw in text_lower for kw in system_keywords):
            return "system_info", {"query": text}

        # ── 5. Web Search Detection ────────────────────────────────
        search_triggers = [
            "search for ",
            "search ",
            "look up ",
            "look up",
            "find information about ",
            "find information on ",
            "google search ",
            "search the web for ",
            "search online for ",
            "find me information about ",
        ]

        for trigger in search_triggers:
            if text_lower.startswith(trigger):
                query = text_lower[len(trigger):].strip().rstrip("?.!,")
                if query and len(query) > 1:
                    logger.info(f"Web search detected: '{query}'")
                    return "web_search", {"query": query}

        # ── 6. Volume Control Detection ───────────────────────────
        if "volume" in text_lower or "mute" in text_lower:
            if any(w in text_lower for w in ["up", "increase", "louder", "raise", "higher"]):
                return "volume", {"action": "up"}
            elif any(w in text_lower for w in ["down", "decrease", "quieter", "lower", "reduce"]):
                return "volume", {"action": "down"}
            elif "mute" in text_lower or "silence" in text_lower:
                return "volume", {"action": "mute"}

        # ── 7. Shutdown JARVIS Detection ───────────────────────────
        shutdown_phrases = [
            "shutdown jarvis",
            "shut down jarvis",
            "goodbye jarvis",
            "bye jarvis",
            "exit jarvis",
            "quit jarvis",
            "go to sleep",
            "power off",
            "turn off jarvis",
            "stop jarvis",
        ]

        if any(phrase in text_lower for phrase in shutdown_phrases):
            return "shutdown", {}

        # ── 8. Default: Conversation ───────────────────────────────
        return "conversation", {}

    # ══════════════════════════════════════════════════════════════
    # SECTION 4 — SECONDARY INTENT UPGRADE
    # ══════════════════════════════════════════════════════════════

    def _upgrade_intent_if_needed(self, intent: str, text: str) -> str:
        """
        Secondary check to upgrade ambiguous 'conversation' intents.

        Whisper sometimes mishears date/time questions:
          "What's the date today?" → "What's dead today?"
          "What is the time?"      → "What is dead?"

        This catch-all looks for time-related words in short
        questions and upgrades them to get_datetime so the
        real clock value is spoken instead of a LLM guess.

        Args:
            intent: The intent detected by detect_intent()
            text:   The original transcribed user text

        Returns:
            Possibly upgraded intent string
        """
        # Only attempt upgrade on conversation intents
        if intent != "conversation":
            return intent

        text_lower = text.lower()
        words      = text_lower.split()

        # Words that suggest a time/date question
        time_hint_words = [
            "time",   "clock",  "hour",   "date",
            "day",    "month",  "year",   "today",
            "now",    "current","stayed", "stated",
            "dead",   "dated",  "late",
        ]

        # Words that suggest it is a question
        question_words = [
            "what", "which", "tell", "how",
            "give", "show",  "get",
        ]

        has_time_hint  = any(w in text_lower for w in time_hint_words)
        has_question   = any(w in text_lower for w in question_words)
        is_short_query = len(words) <= 8

        if has_time_hint and has_question and is_short_query:
            logger.info(
                "Secondary check: upgrading intent "
                "conversation → get_datetime"
            )
            return "get_datetime"

        return intent

    # ══════════════════════════════════════════════════════════════
    # SECTION 5 — MAIN PROCESSING METHOD
    # ══════════════════════════════════════════════════════════════

    def process_command(self, user_text: str) -> Tuple[str, str, Dict]:
        """
        Process a user command completely from text to response.

        This is the only method called by main.py.

        Pipeline inside this method:
        1. Detect primary intent
        2. Apply secondary intent upgrade if needed
        3. Call Groq API for a natural language response
        4. Update conversation history
        5. Return (intent, response, params) to main.py

        main.py then:
        6. Executes system commands based on intent
        7. Chooses what text to speak (system result or LLM response)
        8. Sends text to TTS engine

        Args:
            user_text: Transcribed speech from STT engine

        Returns:
            Tuple of:
              intent   (str)  — what action to take
              response (str)  — what JARVIS says out loud
              params   (dict) — parameters for system executor
        """
        logger.info(f"Processing: '{user_text}'")

        # ── Step 1: Primary intent detection ──
        intent, params = self.detect_intent(user_text)

        # ── Step 2: Secondary upgrade check ──
        intent = self._upgrade_intent_if_needed(intent, user_text)

        logger.info(f"Intent: {intent} | Params: {params}")

        # ── Step 3: Get LLM response ──
        response = self._call_groq(user_text, include_history=True)

        if not response:
            response = (
                "I apologize, Sir — I seem to be having difficulty "
                "reaching my neural network at the moment."
            )

        # ── Step 4: Update conversation history ──
        self.conversation_history.append({
            "role": "user",
            "content": user_text,
        })
        self.conversation_history.append({
            "role": "assistant",
            "content": response,
        })

        # Trim history to stay within token limits
        max_entries = MAX_CONVERSATION_HISTORY * 2
        if len(self.conversation_history) > max_entries:
            self.conversation_history = (
                self.conversation_history[-max_entries:]
            )

        # ── Step 5: Display and return ──
        if SHOW_LLM_RESPONSE:
            print(f"\n🤖 JARVIS: {response}\n")

        return intent, response, params

    # ══════════════════════════════════════════════════════════════
    # SECTION 6 — UTILITY METHODS
    # ══════════════════════════════════════════════════════════════

    def clear_history(self):
        """
        Clear all conversation history.
        Call this to give JARVIS a fresh memory.
        """
        self.conversation_history = []
        logger.info("Conversation history cleared")

    def get_status(self) -> str:
        """
        Return a human-readable status string.
        Useful for debugging and system info displays.
        """
        turns = len(self.conversation_history) // 2
        return (
            f"Provider : {self.provider}\n"
            f"Model    : {self.model}\n"
            f"History  : {turns} conversation turns\n"
            f"Max hist : {MAX_CONVERSATION_HISTORY} turns"
        )

    def get_conversation_summary(self) -> str:
        """
        Return the last few exchanges as a readable string.
        Useful for debugging context issues.
        """
        if not self.conversation_history:
            return "No conversation history yet."

        summary_lines = []
        recent = self.conversation_history[-6:]  # Last 3 exchanges

        for msg in recent:
            role    = "You   " if msg["role"] == "user" else "JARVIS"
            content = msg["content"][:80]
            if len(msg["content"]) > 80:
                content += "..."
            summary_lines.append(f"  {role}: {content}")

        return "\n".join(summary_lines)