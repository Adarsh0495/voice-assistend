# Nova: Production-Grade Local AI Voice Assistant

Nova is a highly extensible, secure, and production-grade local AI voice assistant designed for Linux desktops (**Rocky Linux 9**, **Fedora**, and **Ubuntu**). Operating similarly to Jarvis, Siri, or Alexa, it runs primarily on local compute resources using open-source models for Speech-to-Text (STT), Text-to-Speech (TTS), Wake Word detection, and Large Language Model (LLM) orchestration.

---

## 🚀 Quick Start (Docker Compose)

Spin up the entire PostgreSQL, Ollama (Qwen), and Nova server stack with a single command:

```bash
docker compose up -d
```

1. **Ollama sidecar** will automatically download `qwen2.5-coder:latest` (or the configured Qwen model).
2. **Nova API & React UI** will compile and launch on `http://localhost:8000`.
3. Open `http://localhost:8000` in your browser to view the **Nova Web Dashboard**.

---

## 🛠️ Tech Stack & Local Models
- **Web App API**: FastAPI + Asyncio (Python 3.12+)
- **Speech-to-Text (STT)**: Faster-Whisper (`tiny.en` or `base.en`)
- **Text-to-Speech (TTS)**: Piper TTS (Medium natural voice models)
- **Wake Word Engine**: openWakeWord (Continuous listener for "Nova", "Jarvis", and "Friday")
- **Large Language Model**: Qwen (via Ollama API)
- **Database**: PostgreSQL (SQLAlchemy Async engine + asyncpg)
- **Frontend Dashboard**: React + Vite (Curated dark mode with glassmorphic cards and resource diagnostics gauges)

---

## 📁 Project Architecture

```
nova/
├── api/                  # FastAPI web server, routes, and JSON logger setup
│   ├── routes/           # Router modules (assistant queries, memory, system, plugins)
│   └── main.py           # Server entry point and lifespan scheduler
├── ai/                   # Ollama Qwen API interface and local heuristics parser
│   └── orchestrator.py
├── voice/                # Audio pipelines (Faster-Whisper and Piper TTS queues)
│   ├── stt.py
│   └── tts.py
├── wakeword/             # openWakeWord continuous listener thread
│   └── detector.py
├── actions/              # Automation and execution agent utilities
│   ├── filesystem.py     # File search and CRUD helpers
│   ├── automation.py     # Application launching and window minimization xdotool hooks
│   ├── terminal.py       # Shell command executing and compile errors analyzer
│   └── system_monitor.py # CPU, RAM, Disk, Net metrics and slowness diagnostics
├── security/             # Tier-based safety confirmation interceptor
│   └── rules.py
├── memory/               # Short/Long-term PostgreSQL preferences repository
│   └── long_term.py
├── database/             # Schema definitions and async connection pool
│   ├── connection.py
│   └── models.py
├── plugins/              # Extensible plugins loader (Browser, Email, Git, Filesystem)
│   ├── base.py
│   └── loader.py
├── config/               # Settings parser and default config.yaml
├── tests/                # Unit tests for actions, security rules, and AI matcher
├── logs/                 # Active system log file directory (JSON format)
├── frontend/             # React dashboard frontend code
├── docker/               # Multi-stage Docker API file
└── docs/                 # Detailed documentation guides
```

---

## 📚 Documentation Index

Detailed setup and developer guides are located in the `docs/` directory:

1. **[Installation Guide](file:///home/adarsh/Desktop/voice-assistend/docs/installation.md)**: Standard OS packages, hardware audio libraries, and local models path settings.
2. **[API Reference](file:///home/adarsh/Desktop/voice-assistend/docs/api.md)**: HTTP request/response schemas for queries, confirmations, and metrics.
3. **[Security Model](file:///home/adarsh/Desktop/voice-assistend/docs/security.md)**: Explanation of Level 1, 2, and 3 security tiers and confirmation token validation lifecycle.
4. **[Plugin Development Guide](file:///home/adarsh/Desktop/voice-assistend/docs/plugins.md)**: How to build auto-discoverable plugins extending the `BasePlugin` class.
5. **[Example Commands](file:///home/adarsh/Desktop/voice-assistend/docs/examples.md)**: List of voice trigger phrases for automation, builds, database memories, and critical confirmations.
