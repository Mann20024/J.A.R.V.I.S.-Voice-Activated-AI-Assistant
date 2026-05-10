# core/stt_engine.py  ← COMPLETE REPLACEMENT
# ============================================================
# SPEECH-TO-TEXT ENGINE — ffmpeg-FREE VERSION
# Passes audio as numpy array directly to Whisper
# No temp files, no ffmpeg dependency
# ============================================================

import logging
import time
import io
import os
import wave
import struct
import numpy as np
from typing import Optional

logger = logging.getLogger(__name__)

import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    STT_ENGINE, WHISPER_MODEL_SIZE, WHISPER_LANGUAGE, SHOW_TRANSCRIPTION
)


class STTEngine:
    """
    Speech-to-Text Engine — ffmpeg-Free Version.
    
    Converts audio recordings to text using OpenAI Whisper.
    
    KEY DIFFERENCE from original:
    Instead of saving audio to a temp file (which requires ffmpeg),
    we decode the WAV bytes directly into a numpy float32 array
    and pass that straight to Whisper's transcribe() function.
    
    Whisper accepts:
    - File path (str)     → requires ffmpeg
    - numpy array         → NO ffmpeg needed ✓  ← We use this
    """

    def __init__(self):
        """Initialize the STT engine and load the Whisper model."""
        self.engine = STT_ENGINE
        self.model = None

        if self.engine == "whisper":
            self._setup_whisper()
        else:
            logger.warning(f"Engine '{self.engine}' not recognized, defaulting to whisper")
            self._setup_whisper()

        logger.info(f"STTEngine initialized — engine: {self.engine}")

    def _setup_whisper(self):
        """
        Load the Whisper model into memory.
        
        Model size guide:
        ┌────────┬────────┬──────────┬────────────────────────────┐
        │ Model  │ Size   │ Speed    │ Notes                      │
        ├────────┼────────┼──────────┼────────────────────────────┤
        │ tiny   │  39MB  │ Fastest  │ Testing only               │
        │ base   │  74MB  │ Fast     │ ★ Recommended for start    │
        │ small  │ 244MB  │ Medium   │ Noticeably better accuracy │
        │ medium │ 769MB  │ Slow     │ Very accurate              │
        └────────┴────────┴──────────┴────────────────────────────┘
        
        First run: Whisper auto-downloads the model (~74MB for base).
        Subsequent runs: Loads from cache instantly.
        """
        try:
            import whisper

            logger.info(f"Loading Whisper '{WHISPER_MODEL_SIZE}' model...")
            logger.info("(First run downloads the model — one-time, ~74MB for 'base')")

            self.model = whisper.load_model(WHISPER_MODEL_SIZE)

            logger.info(f"✓ Whisper '{WHISPER_MODEL_SIZE}' model loaded and ready")

        except ImportError:
            logger.error(
                "Whisper is not installed!\n"
                "Run these two commands:\n"
                "  pip install openai-whisper\n"
                "  pip install torch --index-url https://download.pytorch.org/whl/cpu"
            )
            raise

        except Exception as e:
            logger.error(f"Whisper model load failed: {e}")
            raise

    # ──────────────────────────────────────────────────────────────
    # CORE AUDIO CONVERSION UTILITIES
    # ──────────────────────────────────────────────────────────────

    def _wav_bytes_to_numpy(self, wav_bytes: bytes) -> Optional[np.ndarray]:
        """
        Convert raw WAV bytes → float32 numpy array.
        
        This is the KEY function that eliminates the ffmpeg dependency.
        
        How it works:
        1. Open the WAV bytes as a virtual file (no disk I/O)
        2. Read the raw 16-bit integer audio samples
        3. Convert int16 → float32 (normalize to range -1.0 to 1.0)
        4. If stereo, average the channels to make mono
        
        Whisper expects:
        - Format:      float32 numpy array
        - Range:       -1.0 to 1.0
        - Channels:    Mono (single channel)
        - Sample rate: 16000 Hz (we verify this)
        
        Args:
            wav_bytes: Raw WAV audio bytes from AudioCapture.record_command()
            
        Returns:
            float32 numpy array ready for Whisper, or None if conversion fails
        """
        if not wav_bytes or len(wav_bytes) < 44:  # 44 = minimum WAV header size
            logger.error("WAV bytes are too short or empty")
            return None

        try:
            # Open WAV bytes using an in-memory buffer
            # io.BytesIO acts like a file but lives only in RAM
            buffer = io.BytesIO(wav_bytes)

            with wave.open(buffer, 'rb') as wav_file:
                # Read WAV metadata
                num_channels = wav_file.getnchannels()
                sample_width = wav_file.getsampwidth()   # Bytes per sample (2 = int16)
                frame_rate = wav_file.getframerate()     # Should be 16000
                num_frames = wav_file.getnframes()

                logger.debug(
                    f"WAV info → channels: {num_channels}, "
                    f"sample_width: {sample_width}, "
                    f"frame_rate: {frame_rate}, "
                    f"frames: {num_frames}"
                )

                # Validate: Whisper requires 16kHz audio
                if frame_rate != 16000:
                    logger.warning(
                        f"Audio sample rate is {frame_rate}Hz, "
                        f"Whisper expects 16000Hz. "
                        f"Results may be less accurate."
                    )

                # Read ALL raw audio frames as bytes
                raw_audio_bytes = wav_file.readframes(num_frames)

            # ── Convert bytes → int16 numpy array ──
            # struct format: 'h' = signed short (16-bit integer)
            # Each sample is 2 bytes, so total samples = len / 2
            audio_int16 = np.frombuffer(raw_audio_bytes, dtype=np.int16)

            # ── Convert int16 → float32 ──
            # int16 range: -32768 to +32767
            # float32 range we want: -1.0 to +1.0
            # So we divide by 32768.0 (= 2^15)
            audio_float32 = audio_int16.astype(np.float32) / 32768.0

            # ── Handle stereo → mono conversion ──
            if num_channels == 2:
                # Reshape to (num_samples, 2) then average the two channels
                audio_float32 = audio_float32.reshape(-1, 2).mean(axis=1)
                logger.debug("Converted stereo → mono")

            # ── Validate output ──
            if len(audio_float32) == 0:
                logger.error("Audio conversion resulted in empty array")
                return None

            duration = len(audio_float32) / 16000
            logger.debug(
                f"Audio converted: {len(audio_float32)} samples, "
                f"~{duration:.1f}s duration"
            )

            return audio_float32

        except wave.Error as e:
            logger.error(f"WAV parsing error: {e}")
            logger.error("The audio data may be corrupted or in wrong format")
            return None

        except Exception as e:
            logger.error(f"Audio conversion failed: {e}")
            return None

    def _is_audio_too_quiet(self, audio_array: np.ndarray, 
                             threshold: float = 0.005) -> bool:
        """
        Check if the audio is essentially silence.
        
        Prevents Whisper from hallucinating text from empty recordings.
        Whisper will sometimes transcribe silence as "Thank you." or
        "you" — this check prevents those false positives.
        
        Args:
            audio_array: float32 audio array
            threshold: RMS energy below this = silence (0.005 is a good default)
            
        Returns:
            True if audio is too quiet to be real speech
        """
        rms_energy = np.sqrt(np.mean(audio_array ** 2))
        logger.debug(f"Audio RMS energy: {rms_energy:.6f} (threshold: {threshold})")
        return rms_energy < threshold

    # ──────────────────────────────────────────────────────────────
    # TRANSCRIPTION — THE MAIN PUBLIC METHOD
    # ──────────────────────────────────────────────────────────────

    def transcribe(self, audio_bytes: bytes) -> Optional[str]:
        """
        Convert audio bytes → transcribed text.
        
        This is the main method called by main.py's pipeline.
        
        Pipeline:
        WAV bytes → numpy float32 array → Whisper → clean text string
        
        Args:
            audio_bytes: WAV-format audio bytes from AudioCapture
            
        Returns:
            Transcribed text string, or None if transcription failed/empty
        """
        if not audio_bytes:
            logger.warning("transcribe() called with empty audio_bytes")
            return None

        transcription_start = time.time()

        # ── Step 1: Convert WAV bytes → numpy array ──
        logger.info("Converting audio bytes to numpy array...")
        audio_array = self._wav_bytes_to_numpy(audio_bytes)

        if audio_array is None:
            logger.error("Audio conversion failed — cannot transcribe")
            return None

        # ── Step 2: Check if audio has actual content ──
        if self._is_audio_too_quiet(audio_array):
            logger.warning("Audio appears to be silence or too quiet — skipping transcription")
            return None

        # ── Step 3: Send to Whisper for transcription ──
        logger.info("Sending audio to Whisper for transcription...")

        result = self._whisper_transcribe(audio_array)

        # ── Step 4: Report timing ──
        elapsed = time.time() - transcription_start

        if result:
            logger.info(f"✓ Transcription completed in {elapsed:.2f}s: '{result}'")

            if SHOW_TRANSCRIPTION:
                print(f"\n📝 You said: \"{result}\"")
        else:
            logger.warning(f"Transcription returned empty after {elapsed:.2f}s")

        return result

    def _whisper_transcribe(self, audio_array: np.ndarray) -> Optional[str]:
        """
        Run Whisper transcription on a numpy audio array.
        
        We pass the numpy array directly — NO temp file, NO ffmpeg.
        
        Whisper options explained:
        - language="en"     → Tells Whisper it's English (faster, more accurate)
        - fp16=False        → Use 32-bit math (fp16 requires NVIDIA GPU)
        - temperature=0.0   → Greedy decoding (most consistent results)
        - condition_on_previous_text=False → Each transcription is independent
        - no_speech_threshold → Confidence threshold for detecting speech
        
        Args:
            audio_array: float32 numpy array of audio
            
        Returns:
            Cleaned transcription string, or None
        """
        if self.model is None:
            logger.error("Whisper model is not loaded")
            return None

        try:
            result = self.model.transcribe(
                audio_array,                      # ← numpy array, NOT a file path
                language=WHISPER_LANGUAGE,        # "en" for English
                fp16=False,                       # Must be False on CPU
                temperature=0.0,                  # Greedy (consistent) decoding
                condition_on_previous_text=False, # Each utterance is independent
                no_speech_threshold=0.6,          # Below this confidence = no speech
                logprob_threshold=-1.0,           # Log probability threshold
                compression_ratio_threshold=2.4,  # Filter repetitive output
            )

            raw_text = result.get("text", "").strip()

            if not raw_text:
                logger.debug("Whisper returned empty text")
                return None

            # Clean and validate the transcription
            return self._clean_transcription(raw_text)

        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            logger.exception("Full traceback:")
            return None

    def _clean_transcription(self, text: str) -> Optional[str]:
        """
        Clean and validate the raw transcription from Whisper.
        
        Whisper sometimes produces noise artifacts from silence recordings.
        This function filters them out.
        
        Common false positives from silence:
        - "Thank you."
        - "Thank you for watching."
        - "you"
        - "." or ","
        - Single characters
        
        Args:
            text: Raw transcription from Whisper
            
        Returns:
            Cleaned text, or None if the text is a known false positive
        """
        if not text:
            return None

        # Remove leading/trailing whitespace and quotes
        cleaned = text.strip().strip('"').strip("'").strip()

        # Filter: too short to be a real command
        if len(cleaned) < 3:
            logger.debug(f"Filtered too-short transcription: '{cleaned}'")
            return None

        # Filter: known Whisper hallucinations from silence
        silence_hallucinations = {
            "thank you",
            "thank you.",
            "thank you for watching",
            "thank you for watching.",
            "thanks for watching",
            "you",
            "you.",
            ".",
            ",",
            "the",
            "a",
            "an",
            "um",
            "uh",
            "hmm",
            "bye",
            "bye.",
            "goodbye",
            "subtitles by",
            "[music]",
            "[applause]",
            "(music)",
        }

        cleaned_lower = cleaned.lower().rstrip('.').strip()

        if cleaned_lower in silence_hallucinations:
            logger.debug(f"Filtered hallucination: '{cleaned}'")
            return None

        return cleaned