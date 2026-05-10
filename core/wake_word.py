# core/wake_word.py
# ============================================================
# WAKE WORD DETECTION MODULE
# Continuously listens for "Jarvis" to activate the system
# ============================================================

import pyaudio
import struct
import math
import logging
import threading
import time
from typing import Callable, Optional

# Try to import Vosk for wake word detection
try:
    from vosk import Model, KaldiRecognizer
    import json
    VOSK_AVAILABLE = True
except ImportError:
    VOSK_AVAILABLE = False
    print("Vosk not installed. Using energy-based wake detection as fallback.")

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    WAKE_WORDS, WAKE_WORD_SAMPLE_RATE, AUDIO_CHUNK_SIZE,
    VOSK_MODEL_PATH, SHOW_STATUS_UPDATES
)

logger = logging.getLogger(__name__)


class WakeWordDetector:
    """
    Continuously monitors microphone for the wake word.
    
    When "Jarvis" is detected, it calls the provided callback
    function to trigger the rest of the JARVIS pipeline.
    
    Two detection modes:
    1. Vosk-based: Uses local speech recognition (recommended)
    2. Simple energy: Fallback if Vosk unavailable
    """
    
    def __init__(self, on_wake_callback: Callable):
        """
        Initialize the wake word detector.
        
        Args:
            on_wake_callback: Function to call when wake word is detected
                             This will trigger audio recording and processing
        """
        self.on_wake_callback = on_wake_callback
        self.is_listening = False
        self.audio = pyaudio.PyAudio()
        self._listen_thread: Optional[threading.Thread] = None
        
        # Vosk setup
        self.model = None
        self.recognizer = None
        
        if VOSK_AVAILABLE:
            self._setup_vosk()
        else:
            logger.warning("Vosk unavailable - using basic energy detection")
        
        logger.info(f"WakeWordDetector initialized. Listening for: {WAKE_WORDS}")
    
    def _setup_vosk(self):
        """
        Load the Vosk language model.
        
        Vosk needs a model file downloaded to the models/ directory.
        Download from: https://alphacephei.com/vosk/models
        Recommended: vosk-model-small-en-us-0.15 (40MB - perfect for wake word)
        """
        import os
        
        if not os.path.exists(VOSK_MODEL_PATH):
            logger.error(f"""
╔══════════════════════════════════════════════════════════════╗
║                    VOSK MODEL NOT FOUND                       ║
╠══════════════════════════════════════════════════════════════╣
║  Please download the Vosk model:                             ║
║                                                              ║
║  1. Go to: https://alphacephei.com/vosk/models               ║
║  2. Download: vosk-model-small-en-us-0.15.zip                ║
║  3. Extract it to: {VOSK_MODEL_PATH}      ║
║                                                              ║
║  Or run this command:                                        ║
║  python -c "import urllib.request; ..."  (see README)        ║
╚══════════════════════════════════════════════════════════════╝
            """)
            logger.warning("Falling back to energy-based wake detection")
            return
        
        try:
            logger.info("Loading Vosk model... (first time may take a moment)")
            self.model = Model(VOSK_MODEL_PATH)
            self.recognizer = KaldiRecognizer(self.model, WAKE_WORD_SAMPLE_RATE)
            self.recognizer.SetWords(True)
            logger.info("✓ Vosk model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Vosk model: {e}")
            self.model = None
    
    def start_listening(self):
        """
        Start the wake word detection in a background thread.
        
        Uses a daemon thread so it automatically stops when
        the main program exits.
        """
        if self.is_listening:
            logger.warning("Already listening for wake word")
            return
        
        self.is_listening = True
        self._listen_thread = threading.Thread(
            target=self._listening_loop,
            name="WakeWordThread",
            daemon=True  # Dies automatically when main program exits
        )
        self._listen_thread.start()
        logger.info("🎧 Wake word detection started. Say 'Jarvis' to activate.")
        
        if SHOW_STATUS_UPDATES:
            print("\n" + "═" * 60)
            print("  J.A.R.V.I.S. is online and listening...")
            print(f"  Say 'Jarvis' to activate")
            print("═" * 60 + "\n")
    
    def stop_listening(self):
        """Stop the wake word detection loop."""
        self.is_listening = False
        if self._listen_thread:
            self._listen_thread.join(timeout=2.0)
        logger.info("Wake word detection stopped")
    
    def _listening_loop(self):
        """
        The main listening loop - runs continuously in background thread.
        
        This is the core of wake word detection:
        - Opens microphone
        - Processes audio chunks
        - Checks for wake word
        - Calls callback if detected
        """
        stream = None
        
        try:
            stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=WAKE_WORD_SAMPLE_RATE,
                input=True,
                frames_per_buffer=AUDIO_CHUNK_SIZE
            )
            
            if self.model:
                self._vosk_detection_loop(stream)
            else:
                self._simple_detection_loop(stream)
        
        except Exception as e:
            logger.error(f"Wake word detection error: {e}")
        
        finally:
            if stream:
                stream.stop_stream()
                stream.close()
    
    def _vosk_detection_loop(self, stream):
        """
        Use Vosk speech recognition to detect wake word.
        More accurate than energy-based detection.
        
        Args:
            stream: Open PyAudio stream
        """
        logger.info("Starting Vosk-based wake word detection")
        
        while self.is_listening:
            try:
                # Read audio chunk
                data = stream.read(AUDIO_CHUNK_SIZE, exception_on_overflow=False)
                
                # Feed to Vosk recognizer
                if self.recognizer.AcceptWaveform(data):
                    # Full phrase recognized
                    result = json.loads(self.recognizer.Result())
                    text = result.get("text", "").lower().strip()
                    
                    if text:
                        logger.debug(f"Heard: '{text}'")
                        
                        # Check if any wake word is in the recognized text
                        for wake_word in WAKE_WORDS:
                            if wake_word in text:
                                logger.info(f"🚨 Wake word detected: '{text}'")
                                self._on_wake_word_detected()
                                break
                else:
                    # Partial result — stricter check to avoid false triggers
                    partial = json.loads(self.recognizer.PartialResult())
                    partial_text = partial.get("partial", "").lower().strip()

                    # Only trigger on partial if JARVIS is the ONLY word
                    # or the FIRST word — prevents mid-sentence triggers
                    for wake_word in WAKE_WORDS:
                        if partial_text == wake_word:
                            # Exact match on partial — very confident
                            logger.info(f"🚨 Wake word detected (partial exact): '{partial_text}'")
                            self.recognizer.Result()
                            self._on_wake_word_detected()
                            break
                        elif partial_text.startswith(wake_word + " "):
                            # Wake word is at the START of the phrase
                            logger.info(f"🚨 Wake word detected (partial start): '{partial_text}'")
                            self.recognizer.Result()
                            self._on_wake_word_detected()
                            break
                            
            except Exception as e:
                if self.is_listening:
                    logger.error(f"Vosk detection error: {e}")
                    time.sleep(0.1)
    
    def _simple_detection_loop(self, stream):
        """
        Fallback: Simple energy-based detection.
        Less accurate but works without Vosk.
        User must press Enter to activate instead of wake word.
        
        Args:
            stream: Open PyAudio stream
        """
        logger.info("Using simple (energy) wake detection - Press ENTER to activate")
        print("⚠ Vosk not available. Press ENTER to activate JARVIS manually.")
        
        # For fallback, just wait for keyboard input
        while self.is_listening:
            try:
                input()  # Wait for Enter key
                self._on_wake_word_detected()
            except EOFError:
                break
            except KeyboardInterrupt:
                break
    
    def _on_wake_word_detected(self):
        """
        Called when wake word is successfully detected.
        Uses a short beep instead of TTS for faster response.
        """
        # Visual indicator — instant, no delay
        if SHOW_STATUS_UPDATES:
            print("\n" + "─" * 40)
            print("  🟢 JARVIS ACTIVATED — Speak now")
            print("─" * 40 + "\n")

        # Play a short activation beep using Windows
        # This is instant — no TTS delay
        try:
            import winsound
            # Frequency=800Hz, Duration=150ms — short pleasant beep
            winsound.Beep(800, 150)
        except Exception:
            pass  # If beep fails, just continue silently

        # Temporarily pause wake word detection while processing
        was_listening = self.is_listening
        self.is_listening = False

        try:
            self.on_wake_callback()
        except Exception as e:
            logger.error(f"Error in wake callback: {e}")
        finally:
            time.sleep(0.3)
            self.is_listening = was_listening
    
    def cleanup(self):
        """Clean up resources."""
        self.stop_listening()
        self.audio.terminate()