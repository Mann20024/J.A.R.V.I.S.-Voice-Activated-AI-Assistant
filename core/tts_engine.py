# core/tts_engine.py
# ============================================================
# TEXT-TO-SPEECH ENGINE — WINDOWS-RELIABLE VERSION
# Fixes the pyttsx3 silent failure bug on Windows
# ============================================================

import logging
import os
import sys
import time
import subprocess
import tempfile
from typing import Optional

logger = logging.getLogger(__name__)

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    TTS_ENGINE, PYTTSX3_RATE, PYTTSX3_VOLUME,
    PYTTSX3_PREFERRED_VOICE_KEYWORDS
)


class TTSEngine:
    """
    Text-to-Speech Engine — Windows Reliable Version.

    The core problem with pyttsx3 on Windows:
    After the first speak() call, subsequent calls to
    engine.runAndWait() complete silently without producing audio.

    Our solution:
    Reinitialize the pyttsx3 engine before every single speak() call.
    This guarantees fresh state every time and eliminates the bug.

    We also save the selected voice ID on first init so we do not
    have to search for it every time.
    """

    def __init__(self):
        """Initialize TTS and find the best available voice."""
        self.engine_type = TTS_ENGINE
        self._selected_voice_id = None    # Saved voice ID (found once, reused)
        self._rate = PYTTSX3_RATE
        self._volume = PYTTSX3_VOLUME
        self._is_speaking = False

        if self.engine_type == "pyttsx3":
            self._find_best_voice()
        elif self.engine_type == "kokoro":
            self._setup_kokoro()
        else:
            logger.warning(f"Unknown TTS engine '{self.engine_type}', using pyttsx3")
            self.engine_type = "pyttsx3"
            self._find_best_voice()

        logger.info(f"TTSEngine initialized — engine: {self.engine_type}")

    def _find_best_voice(self):
        """
        Find the best available voice on this Windows system.

        We do this ONCE at startup and save the voice ID.
        Then every speak() call reuses the saved ID without
        searching again.

        British voices to look for (in order of preference):
        - Microsoft Hazel (British female)
        - Microsoft George (British male)
        - Microsoft Zira   (American female — decent fallback)
        - Any default voice
        """
        try:
            import pyttsx3

            # Create a temporary engine just to scan voices
            temp_engine = pyttsx3.init()
            voices = temp_engine.getProperty('voices')

            logger.info(f"Found {len(voices)} voices on this system:")

            # Print all available voices
            for voice in voices:
                logger.info(f"  ID:   {voice.id}")
                logger.info(f"  Name: {voice.name}")
                logger.info(f"  ─────")

            # Search for preferred voice keywords
            for voice in voices:
                voice_name_lower = voice.name.lower()
                for keyword in PYTTSX3_PREFERRED_VOICE_KEYWORDS:
                    if keyword.lower() in voice_name_lower:
                        self._selected_voice_id = voice.id
                        logger.info(f"✓ Selected voice: {voice.name}")
                        break
                if self._selected_voice_id:
                    break

            # If no preferred voice found, use whatever is default
            if not self._selected_voice_id and voices:
                self._selected_voice_id = voices[0].id
                logger.info(f"Using default voice: {voices[0].name}")

            # Properly shut down the temporary engine
            temp_engine.stop()
            del temp_engine

            logger.info("✓ Voice selection complete")

        except Exception as e:
            logger.error(f"Voice selection failed: {e}")
            # Continue without a specific voice — will use system default

    def _create_fresh_engine(self):
        """
        Create a brand new pyttsx3 engine instance.

        This is called before EVERY speak() call.
        Creating fresh every time is the reliable fix for
        the Windows pyttsx3 silent failure bug.

        Returns:
            Configured pyttsx3 engine ready to use
        """
        import pyttsx3

        engine = pyttsx3.init()
        engine.setProperty('rate', self._rate)
        engine.setProperty('volume', self._volume)

        # Apply the voice we found during initialization
        if self._selected_voice_id:
            engine.setProperty('voice', self._selected_voice_id)

        return engine

    def speak(self, text: str, blocking: bool = True) -> bool:
        """
        Convert text to speech and play it out loud.

        This is the main method called whenever JARVIS needs to speak.

        How it works:
        1. Clean the text (remove any markdown symbols)
        2. Create a fresh pyttsx3 engine
        3. Queue the text with engine.say()
        4. Play it with engine.runAndWait()
        5. Destroy the engine (prevents state corruption)

        Args:
            text:     The text JARVIS should speak
            blocking: If True, wait until finished before returning
                      If False, return immediately (experimental)

        Returns:
            True if speech succeeded, False if it failed
        """
        # Guard against empty text
        if not text or not text.strip():
            logger.warning("speak() called with empty text — ignoring")
            return False

        # Clean the text for natural speech
        clean_text = self._clean_text_for_speech(text)

        if not clean_text:
            logger.warning("Text was empty after cleaning — ignoring")
            return False

        logger.info(f"Speaking: \"{clean_text[:60]}...\"" if len(clean_text) > 60
                    else f"Speaking: \"{clean_text}\"")

        self._is_speaking = True

        try:
            if self.engine_type == "pyttsx3":
                success = self._speak_pyttsx3_reliable(clean_text)
            elif self.engine_type == "kokoro":
                success = self._speak_kokoro(clean_text)
            else:
                success = self._speak_pyttsx3_reliable(clean_text)

            return success

        except Exception as e:
            logger.error(f"speak() failed with exception: {e}")
            return False

        finally:
            self._is_speaking = False

    def _speak_pyttsx3_reliable(self, text: str) -> bool:
        """
        Speak using pyttsx3 with the fresh-engine-per-call approach.

        This method:
        1. Creates a brand new engine (fresh state)
        2. Says the text
        3. Runs until complete
        4. Explicitly stops and deletes the engine

        Step 4 is critical — it prevents state from leaking
        into the next call.

        Args:
            text: Clean text to speak

        Returns:
            True if successful, False if failed
        """
        engine = None

        try:
            import pyttsx3

            # Create fresh engine for this call
            engine = self._create_fresh_engine()

            # Queue the speech
            engine.say(text)

            # This blocks until speech is complete
            engine.runAndWait()

            return True

        except RuntimeError as e:
            # RuntimeError can happen if the engine loop has issues
            logger.error(f"pyttsx3 RuntimeError: {e}")

            # Try the Windows SAPI fallback approach
            logger.info("Trying Windows SAPI direct fallback...")
            return self._speak_windows_sapi_fallback(text)

        except Exception as e:
            logger.error(f"pyttsx3 speak failed: {e}")
            return False

        finally:
            # ALWAYS clean up the engine — this is what prevents the bug
            if engine:
                try:
                    engine.stop()
                except Exception:
                    pass
                try:
                    del engine
                except Exception:
                    pass

    def _speak_windows_sapi_fallback(self, text: str) -> bool:
        """
        Fallback method using Windows PowerShell SAPI directly.

        If pyttsx3 fails completely, this uses PowerShell to speak
        via Windows built-in text-to-speech. No extra libraries needed.

        This is our nuclear option — almost always works on Windows.

        Args:
            text: Text to speak

        Returns:
            True if successful, False if failed
        """
        try:
            # Escape single quotes in text for PowerShell
            safe_text = text.replace("'", "''")

            # PowerShell command to speak using Windows SAPI
            ps_command = (
                f"Add-Type -AssemblyName System.Speech; "
                f"$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$synth.Rate = -2; "
                f"$synth.Volume = 90; "
                f"$synth.Speak('{safe_text}'); "
                f"$synth.Dispose()"
            )

            result = subprocess.run(
                ["powershell", "-Command", ps_command],
                capture_output=True,
                timeout=60,
                text=True
            )

            if result.returncode == 0:
                logger.info("✓ Windows SAPI fallback succeeded")
                return True
            else:
                logger.error(f"PowerShell SAPI failed: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("PowerShell SAPI timed out")
            return False
        except Exception as e:
            logger.error(f"Windows SAPI fallback failed: {e}")
            return False

    def _speak_kokoro(self, text: str) -> bool:
        """
        Speak using Kokoro neural TTS (higher quality British voice).

        Install with: pip install kokoro sounddevice soundfile

        Args:
            text: Text to speak

        Returns:
            True if successful, False if failed
        """
        try:
            from kokoro import KPipeline
            import sounddevice as sd
            import numpy as np

            pipeline = KPipeline(lang_code='b')  # 'b' = British English

            # Generate and play audio segments
            for _, _, audio in pipeline(text, voice='bm_george', speed=1.0):
                sd.play(audio, samplerate=24000)
                sd.wait()

            return True

        except ImportError:
            logger.error(
                "Kokoro not installed.\n"
                "Run: pip install kokoro sounddevice soundfile\n"
                "Falling back to pyttsx3..."
            )
            return self._speak_pyttsx3_reliable(text)

        except Exception as e:
            logger.error(f"Kokoro failed: {e}")
            return self._speak_pyttsx3_reliable(text)

    def _clean_text_for_speech(self, text: str) -> str:
        """
        Remove markdown and formatting that sounds bad when spoken.

        Whisper and LLMs sometimes include markdown formatting.
        This strips it so JARVIS sounds natural.

        Args:
            text: Raw text possibly containing markdown

        Returns:
            Clean text suitable for speech
        """
        import re

        if not text:
            return ""

        # Remove markdown headers (## Heading)
        text = re.sub(r'#{1,6}\s+', '', text)

        # Remove bold and italic (**text** or *text*)
        text = re.sub(r'\*{1,3}(.+?)\*{1,3}', r'\1', text)
        text = re.sub(r'_{1,3}(.+?)_{1,3}', r'\1', text)

        # Remove bullet points
        text = re.sub(r'^\s*[-*+]\s+', '', text, flags=re.MULTILINE)

        # Remove numbered lists (1. 2. 3.)
        text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)

        # Remove code blocks
        text = re.sub(r'```[\s\S]*?```', 'code block omitted', text)
        text = re.sub(r'`(.+?)`', r'\1', text)

        # Remove URLs
        text = re.sub(r'https?://\S+', 'the link', text)

        # Clean up extra whitespace and newlines
        text = re.sub(r'\n+', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()

        return text

    def set_rate(self, rate: int):
        """
        Change speaking speed.

        Args:
            rate: Words per minute (100=slow, 175=normal, 250=fast)
        """
        self._rate = rate
        logger.info(f"Speech rate set to {rate} WPM")

    def set_volume(self, volume: float):
        """
        Change speaking volume.

        Args:
            volume: Float between 0.0 (silent) and 1.0 (maximum)
        """
        self._volume = max(0.0, min(1.0, volume))
        logger.info(f"Volume set to {self._volume}")

    @property
    def is_speaking(self) -> bool:
        """True if JARVIS is currently speaking."""
        return self._is_speaking

    def test(self) -> bool:
        """
        Run a quick self-test with three phrases.

        Use this to verify TTS is working after any changes.

        Returns:
            True if all three phrases spoke successfully
        """
        test_phrases = [
            "J.A.R.V.I.S. systems online.",
            "All modules are operational, Sir.",
            "Ready to assist you.",
        ]

        print()
        print("Running TTS self-test...")
        print("You should hear three phrases spoken aloud.")
        print()

        all_passed = True

        for i, phrase in enumerate(test_phrases, 1):
            print(f"  Phrase {i}: \"{phrase}\"")
            success = self.speak(phrase)

            if success:
                print(f"           ✓ Spoken successfully")
            else:
                print(f"           ✗ Failed to speak")
                all_passed = False

            # Small pause between phrases
            time.sleep(0.3)

        print()
        if all_passed:
            print("✓ TTS self-test passed — all phrases spoken")
        else:
            print("✗ TTS self-test failed — check logs for details")

        return all_passed