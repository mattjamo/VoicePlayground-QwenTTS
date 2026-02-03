
from fastapi import FastAPI, HTTPException, Body
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Union, List
import uvicorn
import io
import threading
import torch
import soundfile as sf
import base64
import numpy as np
import struct
import traceback

# We'll inject the model manager instance when starting the server
_model_manager = None

app = FastAPI(title="VoicePlayground - QwenTTS API")

class SpeechRequest(BaseModel):
    model: str
    input: str
    voice: Optional[str] = None # Speaker for CustomVoice
    response_format: Optional[str] = "wav" # wav, mp3, pcm
    speed: Optional[float] = 1.0
    stream: Optional[bool] = False # Explicit stream request
    
    # Extra Qwen specific fields
    instruct: Optional[str] = None
    language: Optional[str] = "Auto"
    ref_audio: Optional[str] = None # Path or URL
    ref_text: Optional[str] = None

def float32_to_pcm16(audio_float):
    """Convert float32 audio [-1, 1] to int16 bytes."""
    audio_int16 = (audio_float * 32767).clip(-32768, 32767).astype(np.int16)
    return audio_int16.tobytes()

def generate_wav_header(sample_rate, channels=1, data_size=0xFFFFFFFF):
    """
    Generate a WAV header.
    data_size=0xFFFFFFFF indicates unknown size (for streaming), though some players might dislike it.
    """
    # RIFF chunk
    header = b'RIFF'
    header += struct.pack('<I', 36 + data_size if data_size != 0xFFFFFFFF else 0xFFFFFFFF) # ChunkSize
    header += b'WAVE'
    # fmt chunk
    header += b'fmt '
    header += struct.pack('<I', 16) # Subchunk1Size (16 for PCM)
    header += struct.pack('<H', 1)  # AudioFormat (1 for PCM)
    header += struct.pack('<H', channels) # NumChannels
    header += struct.pack('<I', sample_rate) # SampleRate
    header += struct.pack('<I', sample_rate * channels * 2) # ByteRate
    header += struct.pack('<H', channels * 2) # BlockAlign
    header += struct.pack('<H', 16) # BitsPerSample
    # data chunk
    header += b'data'
    header += struct.pack('<I', data_size) # Subchunk2Size
    return header

@app.post("/v1/audio/speech")
async def generate_speech(request: SpeechRequest):
    global _model_manager
    if not _model_manager:
        raise HTTPException(status_code=503, detail="Server not fully initialized")
    
    if not _model_manager.current_model:
        raise HTTPException(status_code=400, detail="No model loaded on server")

    # Map request to manager.generate args
    kwargs = {}
    if request.language:
        kwargs["language"] = request.language
    
    if request.voice:
        kwargs["speaker"] = request.voice
        
    if request.instruct:
        kwargs["instruct"] = request.instruct
        
    if request.ref_audio:
        kwargs["ref_audio"] = request.ref_audio
        
    if request.ref_text:
        kwargs["ref_text"] = request.ref_text

    try:
        # Determine if we stream
        do_stream = request.stream
        
        gen_output = _model_manager.generate(request.input, stream=do_stream, **kwargs)
        
        if do_stream:
            # Handle (gen, sr) tuple
            if isinstance(gen_output, tuple):
                stream_gen, sr = gen_output
            else:
                stream_gen = gen_output
                sr = 24000 # Default/Fallback

            sample_rate = sr
            
            def iterfile():
                # Yield Header
                yield generate_wav_header(sample_rate)
                try:
                    for chunk in stream_gen:
                        # chunk is likely numpy array or tensor
                        if isinstance(chunk, torch.Tensor):
                            chunk = chunk.cpu().numpy()
                        elif isinstance(chunk, list):
                             chunk = np.array(chunk)
                        
                        if isinstance(chunk, tuple):
                             # Just in case (chunk, sr) nested?
                             c, _ = chunk
                             chunk = c
                        
                        if chunk is not None and len(chunk) > 0:
                             # Ensure shape
                             if chunk.ndim == 2 and chunk.shape[0] == 1:
                                 chunk = chunk.flatten()
                             
                             yield float32_to_pcm16(chunk)
                except Exception as e:
                    print(f"Streaming error: {e}")

            return StreamingResponse(iterfile(), media_type="audio/wav")
        else:
            # Non-streaming
            outputs, sr = gen_output
            if outputs is None or len(outputs) == 0:
                raise HTTPException(status_code=500, detail="Generation failed (no output)")
                
            audio_data = outputs[0] # numpy array
            
            buffer = io.BytesIO()
            sf.write(buffer, audio_data, sr, format="WAV")
            buffer.seek(0)
            
            return StreamingResponse(buffer, media_type="audio/wav")

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

def run_server(model_manager, host="0.0.0.0", port=8000):
    global _model_manager
    _model_manager = model_manager
    uvicorn.run(app, host=host, port=port)

class ServerThread(threading.Thread):
    def __init__(self, model_manager, port=8000):
        super().__init__()
        self.model_manager = model_manager
        self.port = port
        self.server = None
        self._stop_event = threading.Event()

    def run(self):
        config = uvicorn.Config(app, host="0.0.0.0", port=self.port, log_level="info")
        self.server = uvicorn.Server(config)
        self.server.run()

    def stop(self):
        if self.server:
            self.server.should_exit = True
