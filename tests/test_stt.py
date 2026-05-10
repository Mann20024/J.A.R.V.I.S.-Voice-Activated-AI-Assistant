# tests/test_stt.py
# ============================================================
# TEST 2: SPEECH-TO-TEXT TEST
# Run this SECOND to verify microphone + transcription
# Usage: python tests/test_stt.py
# ============================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.audio_capture import AudioCapture
from core.stt_engine import STTEngine

def test_stt():
    print("=" * 50)
    print("  SPEECH-TO-TEXT TEST")
    print("=" * 50)
    
    # Initialize modules
    print("\nInitializing Audio Capture...")
    try:
        audio = AudioCapture()
        print("✓ Audio capture ready")
    except Exception as e:
        print(f"✗ Audio capture failed: {e}")
        print("  → Check microphone is connected")
        print("  → Check PyAudio is installed")
        return False
    
    print("\nInitializing STT Engine (may download model on first run)...")
    try:
        stt = STTEngine()
        print("✓ STT engine ready")
    except Exception as e:
        print(f"✗ STT engine failed: {e}")
        return False
    
    # Run transcription test
    print("\n" + "─" * 40)
    print("Say something clearly after the prompt.")
    print("Talk for up to 10 seconds, then stop speaking.")
    print("─" * 40)
    
    for attempt in range(1, 4):
        print(f"\nAttempt {attempt}/3: Speak now...")
        
        audio_bytes = audio.record_command()
        
        if not audio_bytes:
            print("✗ No audio captured")
            continue
        
        print("Transcribing...")
        text = stt.transcribe(audio_bytes)
        
        if text:
            print(f"✓ Transcribed: '{text}'")
            
            # Save audio for debugging
            audio.save_audio_to_file(audio_bytes, f"logs/test_recording_{attempt}.wav")
            print(f"  (Audio saved to logs/test_recording_{attempt}.wav)")
            
            print("\n" + "=" * 50)
            print("✓ STT TEST PASSED")
            print("=" * 50)
            return True
        else:
            print("✗ Transcription returned empty")
    
    print("\n✗ STT TEST FAILED after 3 attempts")
    return False

if __name__ == "__main__":
    test_stt()