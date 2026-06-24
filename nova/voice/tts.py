import subprocess
import os
import queue
import threading
import logging
import signal
from typing import Optional
from nova.config.settings import settings

logger = logging.getLogger("nova.voice.tts")

class TTSEngine:
    def __init__(self):
        self.model_path = settings.tts_model_path
        self.speed = settings.tts_speed
        self.speech_queue = queue.Queue()
        self.current_process: Optional[subprocess.Popen] = None
        self.lock = threading.Lock()
        self.busy = False

        # Start background playback thread
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def speak(self, text: str):
        """Adds text to the speech queue to be spoken chronologically."""
        logger.info(f"Queuing speech: '{text}'")
        self.speech_queue.put(text)

    def interrupt(self):
        """Kills any active Piper playback process and flushes the speech queue."""
        with self.lock:
            # Clear the queue
            while not self.speech_queue.empty():
                try:
                    self.speech_queue.get_nowait()
                except queue.Empty:
                    break
            
            # Kill current process group
            if self.current_process:
                logger.info("Interrupting active speech playback...")
                try:
                    # Kill the process group (since it's a shell pipeline piper | aplay)
                    os.killpg(os.getpgid(self.current_process.pid), signal.SIGTERM)
                except Exception as e:
                    logger.error(f"Error terminating speech process: {e}")
                self.current_process = None
            self.busy = False

    def is_speaking(self) -> bool:
        """Returns True if there is active speech playback or queued speech."""
        with self.lock:
            return not self.speech_queue.empty() or self.current_process is not None or self.busy

    def _worker(self):
        while True:
            text = self.speech_queue.get()
            try:
                self._play_speech(text)
            except Exception as e:
                logger.error(f"Error during speech synthesis/playback: {e}")
            finally:
                self.speech_queue.task_done()

    def _play_speech(self, text: str):
        if not text:
            return

        with self.lock:
            self.busy = True

        try:
            # Try to locate local piper binary first, otherwise fallback to global PATH
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            local_piper = os.path.join(project_root, "bin", "piper", "piper")
            
            if os.path.exists(local_piper):
                piper_cmd = local_piper
                has_piper = True
            else:
                piper_cmd = "piper"
                import shutil
                has_piper = shutil.which(piper_cmd) is not None
            has_model = os.path.exists(self.model_path) if self.model_path else False
            
            if has_piper and has_model:
                # Shell pipeline: echo "text" | piper --model <model> --output-raw | aplay
                text_escaped = text.replace('"', '\\"')
                cmd = f'echo "{text_escaped}" | {piper_cmd} --model {self.model_path} --length_scale {1.0 / self.speed} --output-raw | aplay -r 22050 -f S16_LE -t raw'
                
                with self.lock:
                    self.current_process = subprocess.Popen(
                        cmd,
                        shell=True,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        preexec_fn=os.setsid
                    )
                
                self.current_process.wait()
                
                with self.lock:
                    self.current_process = None
            else:
                logger.info(f"[Speech Synth]: '{text}'")
                # Simulate speech time
                import time
                time.sleep(min(3.0, len(text) * 0.06))
        finally:
            with self.lock:
                self.busy = False

tts_engine = TTSEngine()
