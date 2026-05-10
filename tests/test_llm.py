# tests/test_llm.py
# ============================================================
# TEST 3: LLM BRAIN TEST
# Run this THIRD to verify Groq API connection
# Usage: python tests/test_llm.py
# ============================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.llm_brain import LLMBrain

def test_llm():
    print("=" * 50)
    print("  LLM BRAIN TEST")
    print("=" * 50)
    
    print("\nConnecting to LLM API...")
    try:
        brain = LLMBrain()
        print("✓ LLM Brain initialized")
    except Exception as e:
        print(f"✗ LLM Brain failed: {e}")
        print("  → Check GROQ_API_KEY in .env file")
        print("  → Check internet connection")
        return False
    
    test_commands = [
        ("What is 2 + 2?", "conversation"),
        ("Open Chrome", "open_app"),
        ("What's the time?", "get_datetime"),
        ("Tell me a joke", "conversation"),
    ]
    
    print("\nTesting command processing:")
    
    for command, expected_intent in test_commands:
        print(f"\n  Command: '{command}'")
        print(f"  Expected intent: {expected_intent}")
        
        try:
            intent, response, params = brain.process_command(command)
            
            print(f"  Detected intent: {intent}")
            print(f"  Response: '{response[:80]}...'")
            
            if response:
                print(f"  ✓ Success")
            else:
                print(f"  ✗ Empty response")
                
        except Exception as e:
            print(f"  ✗ Error: {e}")
    
    print("\n" + "=" * 50)
    print("✓ LLM TEST COMPLETE")
    print("=" * 50)
    return True

if __name__ == "__main__":
    test_llm()