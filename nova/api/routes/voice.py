"""
Voice Management API
Endpoints to list available voices, switch the active voice, and preview a voice.
"""
import os
import json
import logging
import subprocess
import tempfile
from pathlib import Path
from fastapi import APIRouter
from pydantic import BaseModel
from nova.config.settings import settings
from nova.voice.tts import tts_engine

router = APIRouter(prefix="/voice", tags=["Voice"])
logger = logging.getLogger("nova.api.voice")

# ─── Voice catalogue ────────────────────────────────────────────────────────
# All curated voices with human-friendly metadata.
# 'id' matches the stem of the .onnx file in models/.
VOICE_CATALOGUE = [
    {
        "id": "en_US-lessac-medium",
        "name": "Lessac",
        "gender": "Female",
        "accent": "American English",
        "description": "Clear, natural American female voice – the default.",
        "sample": "Hello! I am Nova, your voice assistant."
    },
    {
        "id": "en_US-amy-medium",
        "name": "Amy",
        "gender": "Female",
        "accent": "American English",
        "description": "Warm, expressive American female voice.",
        "sample": "Hi there! How can I help you today?"
    },
    {
        "id": "en_US-hfc_female-medium",
        "name": "HFC Female",
        "gender": "Female",
        "accent": "American English",
        "description": "Professional, crisp American female voice.",
        "sample": "Ready for your commands at any time."
    },
    {
        "id": "en_US-ryan-medium",
        "name": "Ryan",
        "gender": "Male",
        "accent": "American English",
        "description": "Deep, confident American male voice.",
        "sample": "Your request is being processed now."
    },
    {
        "id": "en_US-joe-medium",
        "name": "Joe",
        "gender": "Male",
        "accent": "American English",
        "description": "Friendly, casual American male voice.",
        "sample": "Sure thing! I am on it right away."
    },
    {
        "id": "en_GB-alan-medium",
        "name": "Alan",
        "gender": "Male",
        "accent": "British English",
        "description": "Sophisticated British male voice.",
        "sample": "Quite right. Allow me to assist you."
    },
    {
        "id": "en_GB-jenny_dioco-medium",
        "name": "Jenny",
        "gender": "Female",
        "accent": "British English",
        "description": "Polished, articulate British female voice.",
        "sample": "Lovely! I shall take care of that for you."
    },
]


def _model_path(voice_id: str) -> str:
    return str(Path(settings.models_dir) / f"{voice_id}.onnx")


def _piper_bin() -> str:
    local = str(Path(settings.models_dir).parent / "bin" / "piper" / "piper")
    if os.path.exists(local):
        return local
    return "piper"


# ─── Endpoints ──────────────────────────────────────────────────────────────

@router.get("/list")
def list_voices():
    """Returns the full voice catalogue with availability status."""
    result = []
    current = settings.tts_voice
    for v in VOICE_CATALOGUE:
        available = os.path.exists(_model_path(v["id"]))
        result.append({
            **v,
            "available": available,
            "active": v["id"] == current,
            "model_path": _model_path(v["id"]) if available else None,
        })
    return {"voices": result, "active_voice": current, "speed": settings.tts_speed}


class SetVoiceRequest(BaseModel):
    voice_id: str
    speed: float = None  # optional – keep existing speed if not provided


@router.post("/set")
def set_voice(req: SetVoiceRequest):
    """Hot-switches the active voice. No restart required."""
    model_path = _model_path(req.voice_id)
    if not os.path.exists(model_path):
        return {"success": False, "error": f"Voice model not found: {model_path}"}

    # Update in-memory TTS engine
    tts_engine.model_path = model_path
    tts_engine.speed = req.speed if req.speed is not None else tts_engine.speed

    # Persist to config so it survives restarts
    settings.tts_model_path = model_path
    settings.tts_voice = req.voice_id
    if req.speed is not None:
        settings.tts_speed = req.speed
    try:
        settings.save()
    except Exception as e:
        logger.warning(f"Could not persist voice setting: {e}")

    # Speak confirmation in new voice
    tts_engine.interrupt()
    voice_meta = next((v for v in VOICE_CATALOGUE if v["id"] == req.voice_id), None)
    name = voice_meta["name"] if voice_meta else req.voice_id
    tts_engine.speak(f"Voice changed to {name}.")

    return {"success": True, "active_voice": req.voice_id, "model_path": model_path}


@router.post("/preview/{voice_id}")
def preview_voice(voice_id: str):
    """Plays a short preview of the requested voice without changing the active one."""
    model_path = _model_path(voice_id)
    if not os.path.exists(model_path):
        return {"success": False, "error": "Voice model not found"}

    meta = next((v for v in VOICE_CATALOGUE if v["id"] == voice_id), None)
    sample_text = meta["sample"] if meta else "Hello, this is a voice preview."
    name = meta["name"] if meta else voice_id

    piper = _piper_bin()
    speed = tts_engine.speed
    length_scale = round(1.0 / speed, 3)

    try:
        text_escaped = sample_text.replace('"', '\\"')
        cmd = f'echo "{text_escaped}" | {piper} --model {model_path} --length_scale {length_scale} --output-raw | aplay -r 22050 -f S16_LE -t raw'
        subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, preexec_fn=os.setsid)
        return {"success": True, "voice_id": voice_id, "preview_text": sample_text}
    except Exception as e:
        logger.error(f"Preview failed for {voice_id}: {e}")
        return {"success": False, "error": str(e)}


class SetSpeedRequest(BaseModel):
    speed: float


@router.post("/speed")
def set_speed(req: SetSpeedRequest):
    """Updates TTS playback speed (1.0 = normal, 1.3 = 30% faster)."""
    speed = max(0.5, min(2.5, req.speed))
    tts_engine.speed = speed
    settings.tts_speed = speed
    try:
        settings.save()
    except Exception as e:
        logger.warning(f"Could not persist speed: {e}")
    return {"success": True, "speed": speed}


class SetPersonalityRequest(BaseModel):
    personality: str


@router.get("/personality")
def get_personality():
    """Returns the current assistant personality setting."""
    return {
        "personality": settings.assistant_personality,
        "options": ["Professional", "Casual", "Playful / Flirtatious"]
    }


@router.post("/personality")
def set_personality(req: SetPersonalityRequest):
    """Updates the assistant's personality tone."""
    allowed = ["Professional", "Casual", "Playful / Flirtatious"]
    matching = next((x for x in allowed if x.lower() == req.personality.lower()), None)
    if not matching:
        return {"success": False, "error": f"Invalid personality. Allowed: {allowed}"}
    
    settings.assistant_personality = matching
    try:
        settings.save()
    except Exception as e:
        logger.warning(f"Could not persist personality: {e}")
        
    # Speak a quick confirmation statement matching the tone
    tts_engine.interrupt()
    if matching == "Playful / Flirtatious":
        tts_engine.speak("Personality switched to playful. Let's have some fun!")
    elif matching == "Casual":
        tts_engine.speak("Cool, we are casual now. What's up?")
    else:
        tts_engine.speak("Personality updated to professional mode.")
        
    return {"success": True, "personality": matching}

