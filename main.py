# main.py
# ============================================================
# J.A.R.V.I.S. MAIN EXECUTION LOOP
# The entry point that orchestrates all modules
# ============================================================

"""
J.A.R.V.I.S. - Just A Rather Very Intelligent System
=====================================================

STARTUP SEQUENCE:
1. Initialize all modules
2. Start wake word detection (background thread)
3. When wake word detected → capture audio
4. Transcribe audio to text (STT)
5. Process with LLM (Brain)
6. Execute any system commands
7. Speak the response (TTS)
8. Return to wake word listening

STOP: Press Ctrl+C to safely shut down
"""

import sys
import os
import logging
import threading
import queue
import time
import signal
from typing import Optional

# ─────────────────────────────────────────
# SETUP LOGGING FIRST (before other imports)
# ─────────────────────────────────────────
def setup_logging():
    """Configure logging to both file and console."""
    import colorama
    colorama.init()  # Enable colored output on Windows
    
    # Create logs directory if it doesn't exist
    os.makedirs("logs", exist_ok=True)
    
    # Configure the logging system
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
        handlers=[
            logging.FileHandler("logs/jarvis.log", encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

setup_logging()
logger = logging.getLogger("JARVIS.Main")

# ─────────────────────────────────────────
# NOW IMPORT JARVIS MODULES
# ─────────────────────────────────────────
from core.audio_capture import AudioCapture
from core.wake_word import WakeWordDetector
from core.stt_engine import STTEngine
from core.llm_brain import LLMBrain
from core.tts_engine import TTSEngine
from core.system_executor import SystemExecutor
from config.settings import SHOW_STATUS_UPDATES


# ─────────────────────────────────────────
# DISPLAY BANNER
# ─────────────────────────────────────────
JARVIS_BANNER = """
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║          J . A . R . V . I . S .                                 ║
║     Just A Rather Very Intelligent System                        ║
║                                                                  ║
║     Version: 1.0.0-alpha                                        ║
║     Status:  INITIALIZING                                        ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
"""


class JARVISOrchestrator:
    """
    The master controller that coordinates all JARVIS modules.
    
    Think of this as Tony Stark's main computer that connects
    everything together. It:
    - Holds references to all module instances
    - Manages the main processing pipeline
    - Handles graceful startup and shutdown
    - Catches and handles errors at each stage
    """
    
    def __init__(self):
        """Initialize JARVIS orchestrator."""
        print(JARVIS_BANNER)
        logger.info("=" * 60)
        logger.info("J.A.R.V.I.S. STARTUP SEQUENCE INITIATED")
        logger.info("=" * 60)
        
        # ── Module instances ──
        self.audio_capture: Optional[AudioCapture] = None
        self.wake_detector: Optional[WakeWordDetector] = None
        self.stt_engine: Optional[STTEngine] = None
        self.llm_brain: Optional[LLMBrain] = None
        self.tts_engine: Optional[TTSEngine] = None
        self.system_executor: Optional[SystemExecutor] = None
        
        # ── State management ──
        self.is_running = False
        self.is_processing = False  # Prevent overlapping commands
        
        # ── Processing queue ──
        # Commands are queued so nothing gets lost
        self.command_queue = queue.Queue(maxsize=5)
        
        # ── Statistics ──
        self.stats = {
            "wake_words_detected": 0,
            "commands_processed": 0,
            "errors_encountered": 0,
            "session_start": time.time()
        }
    
    def initialize_modules(self) -> bool:
        """
        Initialize all JARVIS modules in the correct order.
        
        Order matters because some modules depend on others being ready first.
        
        Returns:
            True if all modules initialized successfully, False otherwise
        """
        
        # ── Step 1: Text-to-Speech (init first so JARVIS can speak errors) ──
        logger.info("[1/6] Initializing TTS Engine...")
        try:
            self.tts_engine = TTSEngine()
            logger.info("✓ TTS Engine ready")
        except Exception as e:
            logger.error(f"✗ TTS Engine failed: {e}")
            logger.error("Cannot proceed without TTS - check pyttsx3 installation")
            return False
        
        # ── Step 2: Audio Capture ──
        logger.info("[2/6] Initializing Audio Capture...")
        try:
            self.audio_capture = AudioCapture()
            logger.info("✓ Audio Capture ready")
        except Exception as e:
            logger.error(f"✗ Audio Capture failed: {e}")
            logger.error("Check microphone connection and PyAudio installation")
            return False
        
        # ── Step 3: Speech-to-Text ──
        logger.info("[3/6] Initializing STT Engine (may download model)...")
        try:
            self.stt_engine = STTEngine()
            logger.info("✓ STT Engine ready")
        except Exception as e:
            logger.error(f"✗ STT Engine failed: {e}")
            logger.error("Check Whisper installation: pip install openai-whisper")
            return False
        
        # ── Step 4: LLM Brain ──
        logger.info("[4/6] Initializing LLM Brain (connecting to API)...")
        try:
            self.llm_brain = LLMBrain()
            logger.info("✓ LLM Brain connected")
        except Exception as e:
            logger.error(f"✗ LLM Brain failed: {e}")
            logger.error("Check GROQ_API_KEY in .env file and internet connection")
            return False
        
        # ── Step 5: System Executor ──
        logger.info("[5/6] Initializing System Executor...")
        try:
            self.system_executor = SystemExecutor()
            logger.info("✓ System Executor ready")
        except Exception as e:
            logger.error(f"✗ System Executor failed: {e}")
            # Non-critical - continue without system execution
            logger.warning("System execution features will be disabled")
        
        # ── Step 6: Wake Word Detector ──
        logger.info("[6/6] Initializing Wake Word Detector...")
        try:
            self.wake_detector = WakeWordDetector(
                on_wake_callback=self._on_wake_word_detected
            )
            logger.info("✓ Wake Word Detector ready")
        except Exception as e:
            logger.error(f"✗ Wake Word Detector failed: {e}")
            return False
        
        logger.info("=" * 60)
        logger.info("ALL MODULES INITIALIZED SUCCESSFULLY")
        logger.info("=" * 60)
        
        return True
    
    def startup_greeting(self):
        """Play the startup greeting after all modules are ready."""
        greeting = (
            "J.A.R.V.I.S. systems online, Sir. "
            "All modules are operational and I'm ready to assist."
        )
        
        print(f"\n🤖 JARVIS: {greeting}\n")
        self.tts_engine.speak(greeting)
    
    def _on_wake_word_detected(self):
        """
        Callback triggered when the wake word "Jarvis" is detected.
        
        This starts the command processing pipeline:
        1. Record the command
        2. Transcribe it
        3. Process with LLM
        4. Execute any system commands
        5. Speak the response
        """
        # Prevent overlapping if we're already processing a command
        if self.is_processing:
            logger.debug("Already processing a command, ignoring wake word")
            return
        
        self.is_processing = True
        self.stats["wake_words_detected"] += 1
        
        try:
            self._process_pipeline()
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            self.stats["errors_encountered"] += 1
            
            # Speak an error message so user knows something went wrong
            if self.tts_engine:
                self.tts_engine.speak(
                    "I apologize, Sir. I encountered an error processing that request."
                )
        finally:
            self.is_processing = False
    
    def _process_pipeline(self):
        """
        The main processing pipeline.
        
        This is the core logic flow:
        Audio → Text → Intent → Execute → Speak
        
        Each step has error handling so one failure doesn't crash everything.
        """
        pipeline_start = time.time()
        
        # ════════════════════════════════════════
        # STAGE 1: RECORD AUDIO
        # ════════════════════════════════════════
        if SHOW_STATUS_UPDATES:
            print("🎤 Listening for your command...")

        logger.info("PIPELINE STAGE 1: Audio Recording")

        # Brief pause so microphone does not catch echo of
        # JARVIS's own voice before recording starts
        time.sleep(0.4)      # ← just this line, no import

        audio_bytes = self.audio_capture.record_command()
        
        if not audio_bytes:
            logger.warning("No audio captured - user may not have spoken")
            self.tts_engine.speak("I didn't catch that, Sir. Could you repeat?")
            return
        
        # ════════════════════════════════════════
        # STAGE 2: TRANSCRIBE SPEECH TO TEXT
        # ════════════════════════════════════════
        if SHOW_STATUS_UPDATES:
            print("🔄 Transcribing...")
        
        logger.info("PIPELINE STAGE 2: Speech-to-Text")
        transcription = self.stt_engine.transcribe(audio_bytes)
        
        if not transcription:
            logger.warning("Transcription returned empty - no speech detected")
            self.tts_engine.speak("I'm sorry, I couldn't quite make that out, Sir.")
            return
        
        # ════════════════════════════════════════
        # STAGE 3: PROCESS WITH LLM BRAIN
        # ════════════════════════════════════════
        if SHOW_STATUS_UPDATES:
            print("🧠 Processing with JARVIS brain...")
        
        logger.info("PIPELINE STAGE 3: LLM Processing")
        intent, response_text, params = self.llm_brain.process_command(transcription)
        
        if not response_text:
            logger.warning("LLM returned empty response")
            response_text = "I'm afraid I couldn't generate a response for that, Sir."
        
        # ════════════════════════════════════════
        # STAGE 4: EXECUTE SYSTEM COMMANDS
        # ════════════════════════════════════════
        execution_result = ""

        if intent != "conversation" and self.system_executor:
            logger.info(f"PIPELINE STAGE 4: System Execution ({intent})")

            success, execution_result = self.system_executor.execute_intent(
                intent, params
            )

            if success and execution_result:
                logger.info(f"System execution result: {execution_result}")
            elif not success:
                logger.warning(f"System execution failed for intent: {intent}")

        # ════════════════════════════════════════
        # STAGE 5: CHOOSE WHAT TO SPEAK
        # ════════════════════════════════════════
        logger.info("PIPELINE STAGE 5: TTS Output")

        # For intents where system has REAL data (datetime, system_info),
        # speak the system result directly instead of LLM guess
        system_priority_intents = [
            "get_datetime",   # Real clock time
            "system_info",    # Real CPU/RAM data
            "web_search",     # Confirm browser opened
            "open_app",       # Confirm app launched
            "open_url",       # ← ADD THIS
            "volume",         # Confirm volume changed
        ]

        if intent in system_priority_intents and execution_result:
            # execution_result already contains "Sir" — do not add again
            speech_text = execution_result
        else:
            # Use LLM response for everything else
            speech_text = response_text

        if speech_text:
            print(f"\n🤖 JARVIS speaking: {speech_text[:80]}...")
            self.tts_engine.speak(speech_text)
        
        # ════════════════════════════════════════
        # PIPELINE COMPLETE
        # ════════════════════════════════════════
        pipeline_duration = time.time() - pipeline_start
        self.stats["commands_processed"] += 1
        
        logger.info(
            f"Pipeline complete in {pipeline_duration:.2f}s | "
            f"Intent: {intent} | "
            f"Command #{self.stats['commands_processed']}"
        )
        
        if SHOW_STATUS_UPDATES:
            print(f"\n⏱ Processed in {pipeline_duration:.1f}s\n")
            print("─" * 40)
            print("Listening for 'Jarvis'...")
            print("─" * 40 + "\n")
    
    def run(self):
        """
        Start JARVIS and keep it running.
        
        This is the main entry point that:
        1. Initializes all modules
        2. Starts wake word detection
        3. Keeps running until Ctrl+C
        4. Gracefully shuts down on exit
        """
        # Initialize all modules
        if not self.initialize_modules():
            logger.critical("Module initialization failed. Cannot start JARVIS.")
            print("\n✗ JARVIS failed to start. Check the logs above for details.\n")
            return
        
        # Play startup greeting
        self.startup_greeting()
        
        # Start wake word detection (runs in background thread)
        self.is_running = True
        self.wake_detector.start_listening()
        
        # Setup Ctrl+C handler for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        
        logger.info("JARVIS is fully operational")
        
        # ── Main Loop ──
        # The main thread just waits here while background threads do the work
        # This keeps the program alive and allows for graceful shutdown
        try:
            while self.is_running:
                time.sleep(0.1)  # CPU-friendly wait
                
                # Optional: Print periodic status
                # (Uncomment for debugging)
                # elapsed = time.time() - self.stats['session_start']
                # if int(elapsed) % 60 == 0:  # Every minute
                #     logger.info(f"Session stats: {self.stats}")
        
        except KeyboardInterrupt:
            pass  # Handled by signal handler
        
        finally:
            self.shutdown()
    
    def _signal_handler(self, sig, frame):
        """Handle Ctrl+C gracefully."""
        print("\n\n⏹ Shutdown signal received...")
        self.is_running = False
    
    def shutdown(self):
        """
        Gracefully shut down all JARVIS modules.
        
        Always release resources in reverse initialization order.
        """
        logger.info("JARVIS SHUTDOWN SEQUENCE INITIATED")
        
        # Speak farewell
        if self.tts_engine and not self.is_processing:
            farewell = "Shutting down, Sir. It's been a pleasure."
            print(f"\n🤖 JARVIS: {farewell}")
            self.tts_engine.speak(farewell)
        
        # Stop wake word detection
        if self.wake_detector:
            self.wake_detector.stop_listening()
            logger.info("✓ Wake word detector stopped")
        
        # Stop any active recording
        if self.audio_capture:
            self.audio_capture.cleanup()
            logger.info("✓ Audio capture cleaned up")
        
        # Print session summary
        session_time = time.time() - self.stats['session_start']
        logger.info("SESSION SUMMARY:")
        logger.info(f"  Duration: {session_time/60:.1f} minutes")
        logger.info(f"  Wake words detected: {self.stats['wake_words_detected']}")
        logger.info(f"  Commands processed: {self.stats['commands_processed']}")
        logger.info(f"  Errors encountered: {self.stats['errors_encountered']}")
        
        logger.info("JARVIS shutdown complete")
        print("\n✓ JARVIS offline. Goodbye, Sir.\n")


# ─────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    """
    Start JARVIS.
    
    Usage:
        python main.py
    
    Make sure:
    1. Virtual environment is activated: jarvis_env\\Scripts\\activate
    2. .env file has your GROQ_API_KEY
    3. Microphone is connected and working
    4. Vosk model is in the models/ folder (if using Vosk wake word)
    """
    
    # Create and run the orchestrator
    jarvis = JARVISOrchestrator()
    jarvis.run()