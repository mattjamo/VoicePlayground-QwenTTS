# Use PyTorch base image with CUDA support
FROM pytorch/pytorch:2.1.2-cuda12.1-cudnn8-runtime

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    git \
    # Qt / PySide6 dependencies
    libxcb-cursor0 \
    libxcb-xinerama0 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-randr0 \
    libxcb-render-util0 \
    libxcb-shape0 \
    libxcb-xfixes0 \
    libxcb-sync1 \
    libxcb-shm0 \
    libxkbcommon-x11-0 \
    libdbus-1-3 \
    libfontconfig1 \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libnss3 \
    libasound2 \
    libpulse0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
# We use --no-cache-dir to keep the image small
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Expose the port the server will run on
EXPOSE 8000

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV QWEN_MODEL=Qwen3-TTS-12Hz-1.7B-CustomVoice
ENV PORT=8000
ENV HOST=0.0.0.0
ENV MODELS_DIR=/app/models

# Command to run the application
# We use the entrypoint script created for server-only mode
CMD ["python", "server_entrypoint.py"]
