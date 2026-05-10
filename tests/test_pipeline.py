# tests/test_pipeline.py
# ============================================================
# FULL PIPELINE TEST
# Tests: Audio Capture → STT → LLM Brain → TTS
# All four modules working together in one chain
# ============================================================

# These lines add the JARVIS folder to Python's search path
# so it can find our modules
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run_pipeline_test():
    """
    Tests the complete JARVIS pipeline from voice to response.
    
    What happens:
    1. Loads all four modules
    2. Records your voice
    3. Converts your speech to text (STT)
    4. Sends text to JARVIS brain (LLM)
    5. Speaks the response out loud (TTS)
    """

    print()
    print("=" * 55)
    print("  J.A.R.V.I.S. FULL PIPELINE TEST")
    print("  Voice → STT → LLM → TTS")
    print("=" * 55)
    print()

    # ──────────────────────────────────────────────────────
    # STAGE 1: LOAD ALL MODULES
    # ──────────────────────────────────────────────────────
    print("STAGE 1: Loading all modules...")
    print("─" * 40)

    # Load Audio Capture
    print("  Loading Audio Capture...", end=" ")
    try:
        from core.audio_capture import AudioCapture
        audio = AudioCapture()
        print("✓")
    except Exception as e:
        print(f"✗ FAILED")
        print(f"  Error: {e}")
        print()
        print("  Fix: Check that PyAudio is installed")
        print("  Run: pip install pyaudio")
        return False

    # Load STT Engine
    print("  Loading STT Engine (Whisper)...", end=" ")
    try:
        from core.stt_engine import STTEngine
        stt = STTEngine()
        print("✓")
    except Exception as e:
        print(f"✗ FAILED")
        print(f"  Error: {e}")
        print()
        print("  Fix: Check that Whisper is installed")
        print("  Run: pip install openai-whisper")
        return False

    # Load LLM Brain
    print("  Loading LLM Brain (Groq)...", end=" ")
    try:
        from core.llm_brain import LLMBrain
        brain = LLMBrain()
        print("✓")
    except Exception as e:
        print(f"✗ FAILED")
        print(f"  Error: {e}")
        print()
        print("  Fix: Check your GROQ_API_KEY in the .env file")
        return False

    # Load TTS Engine
    print("  Loading TTS Engine...", end=" ")
    try:
        from core.tts_engine import TTSEngine
        tts = TTSEngine()
        print("✓")
    except Exception as e:
        print(f"✗ FAILED")
        print(f"  Error: {e}")
        print()
        print("  Fix: Check that pyttsx3 is installed")
        print("  Run: pip install pyttsx3")
        return False

    print()
    print("✓ All modules loaded successfully!")
    print()

    # ──────────────────────────────────────────────────────
    # ANNOUNCE READY
    # ──────────────────────────────────────────────────────
    # JARVIS speaks to let you know it is ready
    ready_message = "Pipeline test ready, Sir. Please speak your command after the prompt."
    print(f"JARVIS says: \"{ready_message}\"")
    tts.speak(ready_message)
    print()

    # ──────────────────────────────────────────────────────
    # RUN 3 TEST ROUNDS
    # ──────────────────────────────────────────────────────
    # We do 3 rounds so you can test different commands
    total_rounds = 3
    passed_rounds = 0

    for round_number in range(1, total_rounds + 1):

        print("=" * 55)
        print(f"  ROUND {round_number} of {total_rounds}")
        print("=" * 55)
        print()
        print("Suggested commands to try:")
        print("  - 'What is the capital of France?'")
        print("  - 'Tell me a fun fact'")
        print("  - 'What is two plus two?'")
        print("  - 'Say something in the JARVIS style'")
        print()

        # ── STAGE 2: RECORD VOICE ──────────────────────────
        print("STAGE 2: Recording your voice")
        print("─" * 40)
        print(">>> SPEAK NOW <<<")
        print("(Stop speaking and wait — recording ends automatically)")
        print()

        try:
            audio_bytes = audio.record_command()
        except Exception as e:
            print(f"✗ Recording failed: {e}")
            continue

        # Check if anything was recorded
        if not audio_bytes:
            print("✗ No audio was captured.")
            print("  Possible reasons:")
            print("  - You did not speak")
            print("  - Microphone is not working")
            print("  - SILENCE_THRESHOLD is too high in settings.py")
            print()
            continue

        print(f"✓ Audio captured ({len(audio_bytes)} bytes)")
        print()

        # ── STAGE 3: SPEECH TO TEXT ────────────────────────
        print("STAGE 3: Converting speech to text (Whisper)")
        print("─" * 40)
        print("Transcribing... (may take 2-5 seconds)")

        try:
            transcription = stt.transcribe(audio_bytes)
        except Exception as e:
            print(f"✗ Transcription failed: {e}")
            continue

        if not transcription:
            print("✗ Could not understand the audio.")
            print("  Possible reasons:")
            print("  - Speech was too quiet")
            print("  - Too much background noise")
            print("  - Try speaking more clearly and closer to mic")
            print()
            continue

        print(f"✓ Transcription: \"{transcription}\"")
        print()

        # ── STAGE 4: LLM BRAIN ────────────────────────────
        print("STAGE 4: Sending to JARVIS Brain (LLM)")
        print("─" * 40)
        print("Thinking... (may take 1-3 seconds)")

        try:
            intent, response_text, params = brain.process_command(transcription)
        except Exception as e:
            print(f"✗ LLM processing failed: {e}")
            continue

        if not response_text:
            print("✗ LLM returned empty response")
            continue

        print(f"✓ Intent detected: {intent}")
        print(f"✓ Response: \"{response_text}\"")
        print()

        # ── STAGE 5: TEXT TO SPEECH ───────────────────────
        print("STAGE 5: Speaking the response (TTS)")
        print("─" * 40)
        print("Speaking now... listen to your speakers/headphones")
        print()

        try:
            tts.speak(response_text)
            print("✓ Response spoken successfully")
        except Exception as e:
            print(f"✗ TTS failed: {e}")
            continue

        # Round passed!
        passed_rounds += 1
        print()
        print(f"✓ ROUND {round_number} COMPLETE")

        # Ask if user wants to continue (except after last round)
        if round_number < total_rounds:
            print()
            print("Press ENTER for the next round")
            print("Or type 'q' and press ENTER to stop early")
            user_input = input(">>> ").strip().lower()
            if user_input == 'q':
                print("Stopping early as requested.")
                break
        print()

    # ──────────────────────────────────────────────────────
    # FINAL RESULTS
    # ──────────────────────────────────────────────────────
    print("=" * 55)
    print("  PIPELINE TEST RESULTS")
    print("=" * 55)
    print()
    print(f"  Rounds attempted : {round_number}")
    print(f"  Rounds passed    : {passed_rounds}")
    print(f"  Rounds failed    : {round_number - passed_rounds}")
    print()

    if passed_rounds == round_number:
        result_message = "All pipeline tests passed, Sir. Systems fully operational."
        print("✓ " + result_message)
        tts.speak(result_message)
        print()
        print("  You are ready for the next milestone:")
        print("  Run: python tests/test_wake_word.py")
        return True

    elif passed_rounds > 0:
        result_message = "Pipeline partially working, Sir. Some rounds succeeded."
        print("⚠ " + result_message)
        tts.speak(result_message)
        print()
        print("  Check the error messages above for the failed rounds")
        return True

    else:
        result_message = "Pipeline test failed. Please check the errors above."
        print("✗ " + result_message)
        print()
        print("  Common fixes:")
        print("  1. Check microphone is plugged in and working")
        print("  2. Check .env file has correct GROQ_API_KEY")
        print("  3. Check internet connection is active")
        return False


# ──────────────────────────────────────────────────────────
# THIS RUNS WHEN YOU EXECUTE THE FILE
# ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_pipeline_test()