import os
import sys
import argparse
from backend.model_manager import QwenModelManager
from backend.server import run_server

def main():
    parser = argparse.ArgumentParser(description="VoicePlayground-QwenTTS Server Entry Point")
    parser.add_argument("--model", type=str, help="Model name to load on startup", default=os.getenv("QWEN_MODEL"))
    parser.add_argument("--port", type=int, help="Port to run the server on", default=int(os.getenv("PORT", 8000)))
    parser.add_argument("--host", type=str, help="Host to bind the server to", default=os.getenv("HOST", "0.0.0.0"))
    parser.add_argument("--models-dir", type=str, help="Directory where models are stored", default=os.getenv("MODELS_DIR", "models"))
    
    args = parser.parse_args()

    print(f"Starting VoicePlayground-QwenTTS Server...")
    print(f"Models Directory: {args.models_dir}")
    
    manager = QwenModelManager(models_dir=args.models_dir)
    
    if args.model:
        if not manager.is_model_downloaded(args.model):
            print(f"Model {args.model} not found locally. Attempting to download...")
            try:
                manager.download_model(args.model)
            except Exception as e:
                print(f"Failed to download model: {e}")
                sys.exit(1)
        
        print(f"Loading model: {args.model}...")
        try:
            manager.load_model(args.model)
        except Exception as e:
            print(f"Failed to load model: {e}")
            # We continue even if load fails, server will return 503/400 until model is loaded
    
    print(f"Running server on {args.host}:{args.port}")
    run_server(manager, host=args.host, port=args.port)

if __name__ == "__main__":
    main()
