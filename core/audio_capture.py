# core/audio_capture.py
# ============================================================
# AUDIO CAPTURE MODULE
# Handles microphone input and voice activity detection
# ============================================================

import pyaudio
import wave
import struct
import math
import io
import threading
import logging
from typing import Optional

# Import our settings
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    AUDIO_SAMPLE_RATE, AUDIO_CHANNELS, AUDIO_CHUNK_SIZE,
    SILENCE_THRESHOLD, SILENCE_DURATION, MAX_RECORDING_DURATION
)

logger = logging.getLogger(__name__)


class AudioCapture:
    """
    Handles all microphone interactions.
    
    Think of this as the 'ears' of JARVIS.
    It listens continuously and knows when you've 
    finished speaking by detecting silence.
    """
    
    def __init__(self):
        """Initialize PyAudio and find the best microphone."""
        self.audio = pyaudio.PyAudio()
        self.sample_rate = AUDIO_SAMPLE_RATE
        self.channels = AUDIO_CHANNELS
        self.chunk_size = AUDIO_CHUNK_SIZE
        self.format = pyaudio.paInt16    # 16-bit audio
        self.is_recording = False
        
        # Find and log available microphones
        self._list_microphones()
        logger.info("AudioCapture module initialized successfully")
    
    def _list_microphones(self):
        """List all available microphones for debugging."""
        logger.info("Available audio input devices:")
        for i in range(self.audio.get_device_count()):
            device_info = self.audio.get_device_info_by_index(i)
            if device_info['maxInputChannels'] > 0:
                logger.info(f"  Device {i}: {device_info['name']}")
    
    def _calculate_audio_energy(self, audio_chunk: bytes) -> float:
        """
        Calculate the 'loudness' (RMS energy) of an audio chunk.
        
        Higher number = louder sound = probably speech
        Lower number = quieter = probably silence
        
        Args:
            audio_chunk: Raw audio bytes
            
        Returns:
            Energy level as a float
        """
        # Convert bytes to integers
        count = len(audio_chunk) // 2  # 2 bytes per int16 sample
        format_str = f"{count}h"       # 'h' = short integer (16-bit)
        
        try:
            shorts = struct.unpack(format_str, audio_chunk)
        except struct.error:
            return 0.0
        
        # Calculate Root Mean Square (RMS) - measure of audio energy
        sum_squares = sum(sample * sample for sample in shorts)
        rms = math.sqrt(sum_squares / count) if count > 0 else 0.0
        return rms
    
    def record_command(self) -> Optional[bytes]:
        """
        Record audio until the user stops speaking.
        
        This function:
        1. Opens the microphone
        2. Records while detecting speech
        3. Stops after detecting silence
        4. Returns the recorded audio as bytes
        
        Returns:
            Recorded audio as WAV-format bytes, or None if failed
        """
        logger.info("🎤 Recording command...")
        
        stream = None
        audio_frames = []
        silence_counter = 0
        total_chunks = 0
        
        # Calculate how many chunks = one second of audio
        chunks_per_second = self.sample_rate // self.chunk_size
        max_silence_chunks = int(SILENCE_DURATION * chunks_per_second)
        max_total_chunks = int(MAX_RECORDING_DURATION * chunks_per_second)
        
        try:
            # Open microphone stream
            stream = self.audio.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size
            )
            
            self.is_recording = True
            
            while self.is_recording:
                # Read a chunk of audio
                try:
                    chunk = stream.read(self.chunk_size, exception_on_overflow=False)
                except Exception as e:
                    logger.error(f"Error reading audio: {e}")
                    break
                
                audio_frames.append(chunk)
                total_chunks += 1
                
                # Check energy level
                energy = self._calculate_audio_energy(chunk)
                
                if energy < SILENCE_THRESHOLD:
                    silence_counter += 1
                else:
                    silence_counter = 0  # Reset silence counter when speech detected
                
                # Stop conditions
                if silence_counter >= max_silence_chunks:
                    logger.info("✓ Silence detected, stopping recording")
                    break
                    
                if total_chunks >= max_total_chunks:
                    logger.warning("⚠ Maximum recording duration reached")
                    break
        
        except Exception as e:
            logger.error(f"Failed to record audio: {e}")
            return None
        
        finally:
            self.is_recording = False
            if stream:
                stream.stop_stream()
                stream.close()
        
        # Check if we actually captured anything useful
        if len(audio_frames) < 5:
            logger.warning("Recording too short, ignoring")
            return None
        
        # Convert frames to WAV format in memory
        audio_bytes = self._frames_to_wav_bytes(audio_frames)
        logger.info(f"✓ Recorded {len(audio_frames)} chunks "
                   f"({len(audio_frames) / chunks_per_second:.1f} seconds)")
        return audio_bytes
    
    def _frames_to_wav_bytes(self, frames: list) -> bytes:
        """
        Convert raw audio frames to proper WAV format.
        WAV is needed for Whisper and other STT engines.
        
        Args:
            frames: List of raw audio byte chunks
            
        Returns:
            WAV-formatted bytes
        """
        # Use an in-memory buffer (no need to save to disk)
        buffer = io.BytesIO()
        
        with wave.open(buffer, 'wb') as wav_file:
            wav_file.setnchannels(self.channels)
            wav_file.setsampwidth(self.audio.get_sample_size(self.format))
            wav_file.setframerate(self.sample_rate)
            wav_file.writeframes(b''.join(frames))
        
        buffer.seek(0)
        return buffer.read()
    
    def save_audio_to_file(self, audio_bytes: bytes, filepath: str):
        """
        Save audio bytes to a .wav file.
        Useful for debugging - you can play back what JARVIS heard.
        
        Args:
            audio_bytes: WAV-format audio bytes
            filepath: Where to save the file
        """
        with open(filepath, 'wb') as f:
            f.write(audio_bytes)
        logger.info(f"✓ Audio saved to {filepath}")
    
    def cleanup(self):
        """Properly close PyAudio when shutting down."""
        self.audio.terminate()
        logger.info("AudioCapture cleaned up")
    
    def __del__(self):
        """Ensure cleanup happens even if not called explicitly."""
        try:
            self.audio.terminate()
        except Exception:
            pass