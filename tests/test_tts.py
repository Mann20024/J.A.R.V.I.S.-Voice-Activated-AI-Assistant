# tests/test_tts.py
# ============================================================
# TEST 1: TTS ENGINE TEST
# Run this FIRST to verify your voice output works
# Usage: python tests/test_tts.py
# ============================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.tts_engine import TTSEngine

def test_tts():
    print("=" * 50)
    print("  TTS ENGINE TEST")
    print("=" * 50)
    print("\nInitializing TTS engine...")
    
    try:
        tts = TTSEngine()
        print("✓ TTS engine initialized")
    except Exception as e:
        print(f"✗ TTS initialization failed: {e}")
        return False
    
    test_phrases = [
        "J.A.R.V.I.S. online. How may I assist you, Sir?",
        "All systems are operating within normal parameters.",
        "I am, as ever, at your service.",
    ]
    
    print("\nTesting speech output. You should hear the following phrases:")
    
    for i, phrase in enumerate(test_phrases, 1):
        print(f"\n[{i}] '{phrase}'")
        success = tts.speak(phrase)
        
        if success:
            print(f"     ✓ Success")
        else:
            print(f"     ✗ Failed")
            return False
    
    print("\n" + "=" * 50)
    print("✓ TTS TEST PASSED")
    print("=" * 50)
    return True

if __name__ == "__main__":
    test_tts()