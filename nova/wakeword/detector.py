import os
import logging
import threading
import time
import wave
from typing import Callable
from nova.config.settings import settings
from nova.voice.tts import tts_engine
from nova.voice.stt import stt_engine

logger = logging.getLogger("nova.wakeword.detector")

HAS_OPENWAKEWORD = False
try:
    import openwakeword
    from openwakeword.model import Model
    import numpy as np
    HAS_OPENWAKEWORD = True
except ImportError:
    logger.warning("openwakeword or numpy not installed. Wake Word detector will run in mock/manual mode.")

HAS_PYAUDIO = False
try:
    import pyaudio
    HAS_PYAUDIO = True
except ImportError:
    logger.warning("pyaudio not installed. Microphone capture will run in mock/manual mode.")

class WakeWordDetector:
    def __init__(self, callback: Callable[[str], None] = None):
        """
        callback: Function to invoke when a wake word is detected and command transcribed. 
                  It receives the transcribed user command text.
        """
        self.callback = callback
        self.running = False
        self.detector_thread = None
        self.model = None
        self.chunk_size = 1280
        self.format = 16
        self.channels = 1
        self.rate = 16000
        self.threshold = settings.wakeword_sensitivity

    def start(self):
        if self.running:
            return
        self.running = True
        self.detector_thread = threading.Thread(target=self._run, daemon=True)
        self.detector_thread.start()
        logger.info("Wake Word Detector service started.")

    def stop(self):
        self.running = False
        if self.detector_thread:
            self.detector_thread.join(timeout=2.0)
        logger.info("Wake Word Detector service stopped.")

    def _run(self):
        if HAS_OPENWAKEWORD and HAS_PYAUDIO:
            self._run_live()
        else:
            self._run_mock()

    def _run_live(self):
        try:
            custom_paths = settings.wakeword_model_paths
            if custom_paths:
                self.model = Model(wakeword_models=custom_paths, inference_framework="onnx")
            else:
                self.model = Model(inference_framework="onnx")
                
            loaded_words = list(self.model.models.keys())
            logger.info(f"Loaded wake word classes: {loaded_words}")
            
            p = pyaudio.PyAudio()
            stream = p.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.rate,
                input=True,
                frames_per_buffer=self.chunk_size
            )
            
            logger.info(f"Listening continuously for wake words (threshold: {self.threshold})...")
            
            while self.running:
                data = stream.read(self.chunk_size, exception_on_overflow=False)
                audio_np = np.frombuffer(data, dtype=np.int16)
                
                prediction = self.model.predict(audio_np)
                
                for word, score in prediction.items():
                    if score > 0.3:
                        logger.info(f"Wake word candidate '{word}' score: {score:.2f} (threshold: {self.threshold})")
                        
                    if score >= self.threshold:
                        # Interrupt TTS playback if user speaks the wake word
                        if tts_engine.is_speaking():
                            logger.info("Wake word detected during playback. Interrupting speech...")
                            tts_engine.interrupt()
                            time.sleep(1.0)
                            continue
                            
                        detected = None
                        if "jarvis" in word.lower():
                            detected = "Jarvis"
                        elif "friday" in word.lower():
                            detected = "Friday"
                        elif "nova" in word.lower() or "hey_google" in word.lower() or "alexa" in word.lower():
                            detected = "Nova"
                            
                        if detected:
                            logger.info(f"WAKE WORD DETECTED: {detected} (score: {score:.2f})")
                            tts_engine.interrupt()
                            tts_engine.speak("Yes?")
                            
                            # Give TTS a small window to start playing
                            time.sleep(0.2)
                            # Wait for TTS to finish speaking "Yes?"
                            while tts_engine.is_speaking():
                                time.sleep(0.05)
                                
                            logger.info("Recording speech command for 4 seconds...")
                            frames = []
                            num_chunks = int(4.0 * self.rate / self.chunk_size)
                            for _ in range(num_chunks):
                                if not self.running:
                                    break
                                try:
                                    data_chunk = stream.read(self.chunk_size, exception_on_overflow=False)
                                    frames.append(data_chunk)
                                except Exception as re:
                                    logger.error(f"Error reading audio stream chunk: {re}")
                                    
                            logger.info("Finished recording. Saving WAV file...")
                            try:
                                # Resolve path under log directory
                                from pathlib import Path
                                logs_dir = Path(settings.log_file_path).parent
                                temp_wav_path = str(logs_dir / "temp_command.wav")
                                os.makedirs(os.path.dirname(temp_wav_path), exist_ok=True)
                                
                                wf = wave.open(temp_wav_path, 'wb')
                                wf.setnchannels(self.channels)
                                wf.setsampwidth(p.get_sample_size(pyaudio.paInt16))
                                wf.setframerate(self.rate)
                                wf.writeframes(b''.join(frames))
                                wf.close()
                                
                                logger.info(f"Transcribing command via STT: {temp_wav_path}")
                                transcribed_text = stt_engine.transcribe(temp_wav_path)
                                logger.info(f"STT Transcription: '{transcribed_text}'")
                                
                                if self.callback and transcribed_text.strip():
                                    self.callback(transcribed_text)
                            except Exception as ex:
                                logger.error(f"Error in STT command recording/transcription: {ex}")
                                
                            # Cooldown period to avoid double triggering
                            time.sleep(1.5)
                            
            stream.stop_stream()
            stream.close()
            p.terminate()
            
        except Exception as e:
            logger.error(f"Error in live wake word detection: {e}. Falling back to mock loop.")
            self._run_mock()

    def _run_mock(self):
        logger.info("Wake Word Detector running in mock/manual mode (waiting for keyboard/API trigger).")
        while self.running:
            time.sleep(1.0)
