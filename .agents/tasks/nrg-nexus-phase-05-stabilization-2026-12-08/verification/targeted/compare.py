import json
import time
from pathlib import Path
from nrg_nexus.generation.budget import select_prompt
from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.ollama import OllamaProvider
from test_actual_model import _make_live_retrieval_response

query = "What is the installed capacity of Cedar Solar?"
evidence = _make_live_retrieval_response(query).evidence
_, prompt, estimate, _ = select_prompt(query, evidence, GenerationConfig())
print("upper bound", estimate, flush=True)
provider = OllamaProvider(GenerationConfig(inference_timeout_s=25))
for schema in (False, True):
    payload = dict(model="qwen3:4b", prompt=prompt, raw=True, think=False,
                   stream=False, options=dict(num_ctx=4096, num_predict=512, temperature=0))
    if schema:
        payload["format"] = dict(type="object", properties={
            "answer": {"type": ["string", "null"]},
            "citations": {"type": "array", "items": {"type": "integer"}},
        }, required=["answer", "citations"], additionalProperties=False)
    Path(f"phase05-verification/verification/cedar-{schema}.json").write_text(json.dumps(payload))
start = time.monotonic()
try:
    response = provider.generate(prompt)
    print({k: response[k] for k in ("done_reason", "prompt_eval_count", "eval_count", "total_duration")})
except Exception as exc:
    print(type(exc).__name__, str(exc), "seconds", round(time.monotonic()-start, 2))
    raise SystemExit(1) from None
