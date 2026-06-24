import os
import yaml
from pathlib import Path

# Resolve base paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings:
    def __init__(self, config_path: str = None):
        if not config_path:
            config_path = os.getenv("NOVA_CONFIG_PATH", str(BASE_DIR / "nova" / "config" / "config.yaml"))
        
        self.config_path = config_path
        self._config = {}
        self.load()

    def load(self):
        if os.path.exists(self.config_path):
            with open(self.config_path, "r") as f:
                try:
                    self._config = yaml.safe_load(f) or {}
                except yaml.YAMLError:
                    self._config = {}
        else:
            self._config = {}

    def save(self):
        """Persist the current in-memory config back to config.yaml."""
        with open(self.config_path, "w") as f:
            yaml.safe_dump(self._config, f, default_flow_style=False, allow_unicode=True)

    @property
    def api_host(self) -> str:
        return self._config.get("api", {}).get("host", "0.0.0.0")

    @property
    def api_port(self) -> int:
        return int(self._config.get("api", {}).get("port", 8000))

    @property
    def api_debug(self) -> bool:
        return bool(self._config.get("api", {}).get("debug", True))

    @property
    def database_url(self) -> str:
        db = self._config.get("database", {})
        host = db.get("host", "localhost")
        port = db.get("port", 5432)
        user = db.get("user", "nova")
        password = db.get("password", "novapassword")
        name = db.get("name", "nova_db")
        return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{name}"

    @property
    def ollama_url(self) -> str:
        return self._config.get("ollama", {}).get("url", "http://localhost:11434")

    @property
    def ollama_model(self) -> str:
        return self._config.get("ollama", {}).get("model", "qwen2.5-coder:latest")

    @property
    def stt_model_size(self) -> str:
        return self._config.get("stt", {}).get("model_size", "tiny.en")

    @property
    def stt_device(self) -> str:
        return self._config.get("stt", {}).get("device", "cpu")

    @property
    def tts_model_path(self) -> str:
        return self._config.get("tts", {}).get("model_path", "")

    @tts_model_path.setter
    def tts_model_path(self, value: str):
        self._config.setdefault("tts", {})["model_path"] = value

    @property
    def tts_voice(self) -> str:
        return self._config.get("tts", {}).get("voice", "en_US-lessac-medium")

    @tts_voice.setter
    def tts_voice(self, value: str):
        self._config.setdefault("tts", {})["voice"] = value

    @property
    def tts_speed(self) -> float:
        return float(self._config.get("tts", {}).get("speed", 1.0))

    @tts_speed.setter
    def tts_speed(self, value: float):
        self._config.setdefault("tts", {})["speed"] = float(value)

    @property
    def models_dir(self) -> str:
        """Directory where Piper .onnx voice model files are stored."""
        return str(BASE_DIR / "models")

    @property
    def wakeword_sensitivity(self) -> float:
        return float(self._config.get("wakeword", {}).get("sensitivity", 0.5))

    @property
    def wakeword_model_paths(self) -> list:
        return self._config.get("wakeword", {}).get("model_paths", [])

    @property
    def security_rules(self) -> dict:
        return self._config.get("security", {}).get("rules", {})

    @property
    def bypass_safety(self) -> bool:
        return bool(self._config.get("security", {}).get("bypass_safety", False))

    @property
    def log_level(self) -> str:
        return self._config.get("logging", {}).get("level", "INFO")

    @property
    def log_file_path(self) -> str:
        return str(BASE_DIR / self._config.get("logging", {}).get("file_path", "nova/logs/nova.json"))

    @property
    def assistant_personality(self) -> str:
        return self._config.get("assistant", {}).get("personality", "professional")

    @assistant_personality.setter
    def assistant_personality(self, value: str):
        self._config.setdefault("assistant", {})["personality"] = value

    def get_security_level(self, action: str) -> int:
        # Check matching action, defaulting to Level 2 (Protected) if action is unknown or not set.
        return self.security_rules.get(action, 2)

settings = Settings()
