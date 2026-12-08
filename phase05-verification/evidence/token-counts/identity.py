import hashlib
from pathlib import Path
from nrg_nexus.generation.budget import select_prompt
from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.ollama import OllamaProvider

provider = OllamaProvider()
show = provider.model_info()
model = show["model_info"]
print({key: model[key] for key in (
    "general.architecture", "tokenizer.ggml.model", "tokenizer.ggml.pre", "qwen3.context_length"
)})
print("installed template SHA-256", hashlib.sha256(show["template"].encode()).hexdigest())
from inspect import getsource
print("application raw wrapper selector SHA-256", hashlib.sha256(getsource(select_prompt).encode()).hexdigest())
print("model digest", next(m["digest"] for m in provider.health()["models"] if m["name"] == "qwen3:4b"))
