import os
import shutil
import torch
import soundfile as sf
from huggingface_hub import snapshot_download, hf_hub_download
from qwen_tts import Qwen3TTSModel
import gc

class QwenModelManager:
    def __init__(self, models_dir="models"):
        self.models_dir = os.path.abspath(models_dir)
        if not os.path.exists(self.models_dir):
            os.makedirs(self.models_dir)
        
        self.current_model = None
        self.current_model_name = None
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        
        # Mapping of friendly names to HF repo IDs
        self.AVAILABLE_MODELS = {
            "Qwen3-TTS-12Hz-1.7B-Base": "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
            "Qwen3-TTS-12Hz-1.7B-CustomVoice": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
            "Qwen3-TTS-12Hz-1.7B-VoiceDesign": "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
            "Qwen3-TTS-12Hz-0.6B-CustomVoice": "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
            "Qwen3-TTS-12Hz-0.6B-Base": "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
        }

    def get_available_models(self):
        """Returns a dict of model friendly names to their download status (bool)."""
        status = {}
        for name, repo_id in self.AVAILABLE_MODELS.items():
            model_path = os.path.join(self.models_dir, name)
            is_downloaded = os.path.exists(model_path) and len(os.listdir(model_path)) > 0
            status[name] = is_downloaded
        return status

    def is_model_downloaded(self, model_name):
        model_path = os.path.join(self.models_dir, model_name)
        return os.path.exists(model_path) and len(os.listdir(model_path)) > 0

    def download_model(self, model_name, progress_callback=None):
        """
        Downloads the model from HF.
        """
        if model_name not in self.AVAILABLE_MODELS:
            raise ValueError(f"Unknown model: {model_name}")

        repo_id = self.AVAILABLE_MODELS[model_name]
        local_dir = os.path.join(self.models_dir, model_name)
        
        print(f"Downloading {model_name} from {repo_id} to {local_dir}...")
        snapshot_download(repo_id=repo_id, local_dir=local_dir)
        print(f"Download complete: {model_name}")

    def delete_model(self, model_name):
        if self.current_model_name == model_name:
            self.unload_model()
            
        local_dir = os.path.join(self.models_dir, model_name)
        if os.path.exists(local_dir):
            shutil.rmtree(local_dir)
            print(f"Deleted model: {model_name}")
        else:
            print(f"Model path not found: {local_dir}")

    def load_model(self, model_name):
        if model_name not in self.AVAILABLE_MODELS:
            raise ValueError(f"Unknown model: {model_name}")
            
        if self.current_model_name == model_name and self.current_model is not None:
            return # Already loaded

        self.unload_model() # Unload previous if any

        local_dir = os.path.join(self.models_dir, model_name)
        if not self.is_model_downloaded(model_name):
             raise FileNotFoundError(f"Model {model_name} is not downloaded to {local_dir}. Please download it first.")

        print(f"Loading {model_name} from {local_dir}...")
        print(torch.cuda.is_available()) 
         
        self.current_model = Qwen3TTSModel.from_pretrained(
            local_dir,
            device_map=self.device,
            dtype=torch.bfloat16, #if self.device == "cuda" else torch.float32,
            attn_implementation="flash_attention_2" #if self.device == "cuda" else "eager"
        )
        self.current_model_name = model_name
        print(next(self.current_model.model.parameters()).device)
        #print(self.current_model.vocoder.device)
        for name, param in self.current_model.model.named_parameters():
            print("Param:", name, "dtype:", param.dtype)
            break
        
        print(f"Loaded {model_name}")

    def unload_model(self):
        if self.current_model is not None:
            del self.current_model
            self.current_model = None
            self.current_model_name = None
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            print("Model unloaded")

    def get_supported_speakers(self):
        if not self.current_model:
            return []
        if hasattr(self.current_model, "get_supported_speakers"):
            return self.current_model.get_supported_speakers()
        return []

    def get_supported_languages(self):
        if not self.current_model:
            return []
        if hasattr(self.current_model, "get_supported_languages"):
            return self.current_model.get_supported_languages()
        return []

    def get_sample_rate(self):
        # Return default 24000 if unknown, or try to find from model config
        # Qwen3-TTS usually 24000
        return 24000

    def generate(self, text, stream=False, **kwargs):
        """
        Generic generation method that dispatches based on model type.
        kwargs should contain arguments specific to the model type:
        - Base: ref_audio, ref_text, voice_clone_prompt
        - CustomVoice: speaker, language, instruct
        - VoiceDesign: language, instruct
        """
        if not self.current_model:
            raise RuntimeError("No model loaded")

        model_type = "Base"
        if "CustomVoice" in self.current_model_name:
            model_type = "CustomVoice"
        elif "VoiceDesign" in self.current_model_name:
            model_type = "VoiceDesign"

        # Qwen uses non_streaming_mode=True by default. 
        # If stream=True, we pass non_streaming_mode=False
        kwargs["non_streaming_mode"] = not stream

        outputs = None
        sr = None
        
        # Prepare method
        method = None
        if model_type == "CustomVoice":
            method = self.current_model.generate_custom_voice
            # CustomVoice args handling
            kv = {
                "text": text,
                "language": kwargs.get("language", "Auto"),
                "speaker": kwargs.get("speaker"),
                "instruct": kwargs.get("instruct"),
                "non_streaming_mode": not stream
            }
        elif model_type == "VoiceDesign":
            method = self.current_model.generate_voice_design
            kv = {
                "text": text,
                "language": kwargs.get("language", "Auto"),
                "instruct": kwargs.get("instruct"),
                "non_streaming_mode": not stream
            }
        elif model_type == "Base":
            method = self.current_model.generate_voice_clone
            kv = {
                "text": text,
                "language": kwargs.get("language", "Auto"),
                "ref_audio": kwargs.get("ref_audio"),
                "ref_text": kwargs.get("ref_text"),
                "voice_clone_prompt": kwargs.get("voice_clone_prompt"),
                "non_streaming_mode": not stream
            }

        if stream:
            # Streaming mode returns a generator
            return method(**kv)
        else:
            return method(**kv)
