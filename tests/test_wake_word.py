# tests/test_wake_word.py
# ============================================================
# TEST 4: WAKE WORD DETECTION TEST
# Run this FOURTH to verify wake word detection
# Usage: python tests/test_wake_word.py
# ============================================================

import sys
import os
import time
import threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.wake_word import WakeWordDetector

def test_wake_word():
    print("=" * 50)
    print("  WAKE WORD DETECTION TEST")
    print("=" * 50)
    
    detection_count = [0]  # Use list for mutable closure
    
    def on_wake(self=None):
        detection_count[0] += 1
        print(f"\n✓ Wake word detected! (Count: {detection_count[0]})")
    
    print("\nInitializing Wake Word Detector...")
    try:
        detector = WakeWordDetector(on_wake_callback=on_wake)
        print("✓ Detector initialized")
    except Exception as e:
        print(f"✗ Detector failed: {e}")
        return False
    
    print("\nStarting detection. Say 'Jarvis' 3 times.")
    print("You have 30 seconds. Press Ctrl+C to stop early.")
    print("─" * 40)
    
    detector.start_listening()
    
    start_time = time.time()
    timeout = 30
    
    try:
        while time.time() - start_time < timeout:
            if detection_count[0] >= 3:
                print("\n✓ Successfully detected 3 wake words!")
                break
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nTest interrupted")
    
    detector.stop_listening()
    
    print(f"\nDetections: {detection_count[0]}/3")
    
    if detection_count[0] > 0:
        print("\n✓ WAKE WORD TEST PASSED")
        return True
    else:
        print("\n✗ WAKE WORD TEST FAILED - No detections")
        print("  → Speak more clearly")
        print("  → Check microphone")
        print("  → Verify Vosk model is in models/ folder")
        return False

if __name__ == "__main__":
    test_wake_word()