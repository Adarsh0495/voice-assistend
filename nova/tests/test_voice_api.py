import os
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from nova.api.main import app
from nova.config.settings import settings
from nova.api.routes.voice import VOICE_CATALOGUE

client = TestClient(app)

def test_list_voices():
    with patch("nova.api.routes.voice.settings") as mock_settings, \
         patch("nova.api.routes.voice.os.path.exists") as mock_exists:
        
        mock_settings.models_dir = "/mock/models"
        mock_settings.tts_voice = "en_US-lessac-medium"
        mock_settings.tts_speed = 1.3
        
        def side_effect(path):
            return "en_US-lessac-medium" in path
        mock_exists.side_effect = side_effect
        
        res = client.get("/api/voice/list")
        assert res.status_code == 200
        data = res.json()
        assert "voices" in data
        assert "active_voice" in data
        assert data["active_voice"] == "en_US-lessac-medium"
        assert data["speed"] == 1.3
        
        # Check that Lessac is available and active
        lessac = next(v for v in data["voices"] if v["id"] == "en_US-lessac-medium")
        assert lessac["available"] is True
        assert lessac["active"] is True
        
        # Check that others are not available
        amy = next(v for v in data["voices"] if v["id"] == "en_US-amy-medium")
        assert amy["available"] is False
        assert amy["active"] is False

def test_set_speed():
    with patch("nova.api.routes.voice.tts_engine") as mock_tts, \
         patch("nova.api.routes.voice.settings") as mock_settings:
        
        res = client.post("/api/voice/speed", json={"speed": 1.5})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["speed"] == 1.5
        
        assert mock_tts.speed == 1.5
        assert mock_settings.tts_speed == 1.5
        mock_settings.save.assert_called_once()

def test_set_voice():
    with patch("nova.api.routes.voice.tts_engine") as mock_tts, \
         patch("nova.api.routes.voice.settings") as mock_settings, \
         patch("nova.api.routes.voice.os.path.exists", return_value=True):
        
        mock_settings.models_dir = "/mock/models"
        
        res = client.post("/api/voice/set", json={"voice_id": "en_US-lessac-medium", "speed": 1.4})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["active_voice"] == "en_US-lessac-medium"
        
        assert mock_tts.model_path == "/mock/models/en_US-lessac-medium.onnx"
        assert mock_tts.speed == 1.4
        assert mock_settings.tts_model_path == "/mock/models/en_US-lessac-medium.onnx"
        assert mock_settings.tts_voice == "en_US-lessac-medium"
        assert mock_settings.tts_speed == 1.4
        mock_settings.save.assert_called_once()
        mock_tts.interrupt.assert_called_once()
        mock_tts.speak.assert_called_once_with("Voice changed to Lessac.")

def test_preview_voice():
    with patch("nova.api.routes.voice.os.path.exists", return_value=True), \
         patch("nova.api.routes.voice.subprocess.Popen") as mock_popen, \
         patch("nova.api.routes.voice.tts_engine") as mock_tts:
        
        mock_tts.speed = 1.0
        
        res = client.post("/api/voice/preview/en_US-lessac-medium")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["voice_id"] == "en_US-lessac-medium"
        
        mock_popen.assert_called_once()


def test_get_personality():
    with patch("nova.api.routes.voice.settings") as mock_settings:
        mock_settings.assistant_personality = "Casual"
        
        res = client.get("/api/voice/personality")
        assert res.status_code == 200
        data = res.json()
        assert data["personality"] == "Casual"
        assert "Casual" in data["options"]


def test_set_personality():
    with patch("nova.api.routes.voice.settings") as mock_settings, \
         patch("nova.api.routes.voice.tts_engine") as mock_tts:
        
        res = client.post("/api/voice/personality", json={"personality": "Playful / Flirtatious"})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["personality"] == "Playful / Flirtatious"
        
        assert mock_settings.assistant_personality == "Playful / Flirtatious"
        mock_settings.save.assert_called_once()
        mock_tts.interrupt.assert_called_once()
        mock_tts.speak.assert_called_once_with("Personality switched to playful. Let's have some fun!")


def test_execute_terminal_command():
    with patch("nova.api.routes.system.subprocess.run") as mock_run:
        mock_result = MagicMock()
        mock_result.stdout = "Files listed"
        mock_result.stderr = ""
        mock_result.returncode = 0
        mock_run.return_value = mock_result
        
        # Test default timeout
        res = client.post("/api/system/terminal", json={"command": "ls"})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["stdout"] == "Files listed"
        assert data["stderr"] == ""
        assert data["exit_code"] == 0
        
        mock_run.assert_any_call(
            "ls",
            shell=True,
            capture_output=True,
            text=True,
            timeout=30.0
        )
        
        # Test custom timeout override
        res_custom = client.post("/api/system/terminal", json={"command": "sleep 10", "timeout": 60.0})
        assert res_custom.status_code == 200
        data_custom = res_custom.json()
        assert data_custom["success"] is True
        
        mock_run.assert_any_call(
            "sleep 10",
            shell=True,
            capture_output=True,
            text=True,
            timeout=60.0
        )



