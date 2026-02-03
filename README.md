# VoicePlayground-QwenTTS

VoicePlayground-QwenTTS is a powerful Text-to-Speech (TTS) application based on the Qwen3-TTS model. It features a full PySide6 GUI for interactive use and a FastAPI-based server for OpenAI-compatible API integration.

## Features
- **High-Quality TTS**: Leveraging Qwen3-TTS models (1.7B and 0.6B).
- **Three Modes**:
  - **Voice Cloning**: Clone a voice using a reference audio and transcript.
  - **Custom Voice**: Choose from pre-defined high-quality speakers.
  - **Voice Design**: Describe the type of voice you want in natural language.
- **Real-time Streaming**: Low-latency audio generation with streaming support.
- **Docker Support**: Run the full GUI or headless API server in containers.
- **OpenAI Compatible API**: Integrate easily with other applications.

---

## 🚀 Running Locally

### Prerequisites
- Python 3.9+ 
- NVIDIA GPU with 8GB+ VRAM (recommended)
- [CUDA Toolkit](https://developer.nvidia.com/cuda-downloads) installed.

### Setup
1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd VoicePlayground-QwenTTS
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the Application**:
   ```bash
   python main.py
   ```

---

## 🐳 Running in Docker (WSL2 / Linux)

Running in Docker is the easiest way to manage dependencies like `ffmpeg`, `libsndfile`, and complex Qt libraries.

### Prerequisites
- **Docker Desktop** with WSL2 backend.
- **NVIDIA Container Toolkit** installed.
- **WSLg** (for running the GUI). Update WSL with `wsl --update`.

### Using Docker Compose (Recommended)

1. **Build the image**:
   ```bash
   docker-compose build
   ```

2. **Run the GUI (main.py)**:
   This will launch the application window on your Windows desktop.
   ```bash
   docker-compose up VoicePlayground-gui
   ```

3. **Run the API Server (Headless)**:
   If you only want the OpenAI-compatible API on port 8000:
   ```bash
   docker-compose up VoicePlayground-server
   ```

### Volume Mounting
By default, the `docker-compose.yml` mounts yours local `models/` folder. This ensures that models you download are persisted and not lost when the container stops.

---

## 🛠️ API Usage

Once the server is running (locally or in Docker), you can generate speech using standard HTTP requests:

```bash
curl -X POST http://localhost:8000/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen3-TTS-12Hz-1.7B-CustomVoice",
    "input": "Hello world, I am running in a container!",
    "voice": "Vivian"
  }' \
  --output feedback.wav
```

## Troubleshooting
- **No GUI in Docker**: Ensure you are using WSL2 and have run `wsl --update`. The `VoicePlayground-gui` service requires WSLg to be active.
- **CUDA Errors**: Verify that your NVIDIA drivers are up to date and Docker has permission to use the GPU (NVIDIA Container Toolkit).
- **Missing Audio**: If running in Docker, ensure your PulseAudio/WSLg audio services are running on the host.
