# Nova Installation & Setup Guide

This guide details how to install and run the Nova Local AI Voice Assistant on **Rocky Linux 9**, **Fedora**, and **Ubuntu**.

---

## 1. System Dependencies Setup

Nova requires Python 3.12+, PostgreSQL (or Docker), and audio headers (for PyAudio/microphone capture).

### Ubuntu
```bash
sudo apt update
sudo apt install -y python3-dev python3-pip portaudio19-dev libasound2-dev git curl
```

### Fedora
```bash
sudo dnf install -y python3-devel portaudio-devel alsa-lib-devel git curl
```

### Rocky Linux 9
```bash
# Enable EPEL repository
sudo dnf install -y epel-release
sudo dnf install -y python3-devel portaudio-devel alsa-lib-devel git curl
```

---

## 2. Docker & Containerized Orchestration (Recommended)

The easiest way to run Nova's API, PostgreSQL, and Ollama is using Docker Compose.

### Install Docker & Compose
```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo systemctl enable --now docker
```

### Run Nova Stack
In the project root directory, run:
```bash
docker compose up -d
```
This starts:
1. **PostgreSQL** (`nova_postgres` at `localhost:5432`)
2. **Ollama** (`nova_ollama` at `localhost:11434`)
3. **Qwen model puller sidecar** (automatically downloads `qwen2.5-coder:latest` to Ollama)
4. **Nova API & React Dashboard** (at `http://localhost:8000`)

---

## 3. Host-based Manual Setup

If you wish to run the voice loop or the API server directly on your host machine (highly recommended for microphone and window automation compatibility):

### Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Setup Local Models

#### Piper TTS Voice Model
Create a directory to house the Piper ONNX model:
```bash
sudo mkdir -p /opt/piper/voices/
sudo wget -O /opt/piper/voices/en_US-lessac-medium.onnx https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx
sudo wget -O /opt/piper/voices/en_US-lessac-medium.onnx.json https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json
```

#### Install Piper Binary
Make sure the `piper` executable is in your PATH.
```bash
wget https://github.com/rhasspy/piper/releases/download/v1.2.0/piper_amd64.tar.gz
tar -xf piper_amd64.tar.gz
sudo mv piper/piper /usr/local/bin/
sudo mv piper/lib* /usr/local/lib/
```

### Run Assistant API
Ensure PostgreSQL and Ollama are running (either locally or via Docker Compose), then run:
```bash
uvicorn nova.api.main:app --reload --host 0.0.0.0 --port 8000
```
Visit `http://localhost:8000/docs` to view the FastAPI interactive documentation.

### Run React Frontend Development Server
```bash
cd frontend
npm install
npm run dev
```
Visit `http://localhost:5173` to interact with the dashboard.
