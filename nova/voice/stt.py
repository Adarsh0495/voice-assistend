import os
import logging
from nova.config.settings import settings

logger = logging.getLogger("nova.voice.stt")

HAS_WHISPER = False
try:
    from faster_whisper import WhisperModel
    HAS_WHISPER = True
except ImportError:
    logger.warning("faster-whisper not installed. Speech-to-Text will run in mock/fallback mode.")

class STTEngine:
    def __init__(self):
        self.model_size = settings.stt_model_size
        self.device = settings.stt_device
        self.compute_type = "float32"
        self.model = None
        
        if HAS_WHISPER:
            try:
                self.model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
                logger.info(f"Loaded Faster-Whisper model: {self.model_size} on {self.device}")
            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}. Speech-to-Text will run in fallback mode.")
                self.model = None

    def transcribe(self, audio_file_path: str) -> str:
        """Transcribes an audio file to text."""
        if not os.path.exists(audio_file_path):
            logger.warning(f"Audio file not found: {audio_file_path}")
            return ""
            
        if self.model:
            try:
                segments, info = self.model.transcribe(audio_file_path, beam_size=1, language="en")
                text = " ".join([segment.text for segment in segments]).strip()
                logger.info(f"Transcribed successfully. Language: {info.language} ({info.language_probability:.2f})")
                return text
            except Exception as e:
                logger.error(f"Error during transcription: {e}")
                return ""
        else:
            logger.info(f"[Fallback STT] Reading mock transcription for {audio_file_path}")
            return "Nova open Chrome"

stt_engine = STTEngine()
