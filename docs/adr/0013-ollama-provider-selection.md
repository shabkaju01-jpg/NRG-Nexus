# ADR 0013 — Ollama provider selection and loopback-only constraint

Status: Accepted (Phase 05)

## Context

Phase 05 must call an LLM to generate grounded answers from retrieval evidence.
The candidate providers were:

1. **Ollama local server** (`http://127.0.0.1:11434`) with an already-installed
   model.
2. **OpenAI API / other cloud LLM APIs** (GPT-4o, Claude, etc.).
3. **llama.cpp directly** (C++ library with Python bindings).
4. **HuggingFace Transformers pipeline** (Python-native inference).

The user confirmed that Qwen3 4B (Q4_K_M, 2.5 GB) is already installed and
running on Ollama. The project constraints from AGENTS.md and the requirements
are: CPU-only, no paid runtime API, no GPU, no cloud services, loopback-only
network access.

The model's default parameters (from `ollama show qwen3:4b`):
- `temperature=0.6`, `top_k=20`, `top_p=0.95`, `repeat_penalty=1`
- `think=true` (default: chain-of-thought enabled)
- Context length: 262 144 tokens (model maximum)

## Decision

Use **Ollama** as the sole LLM provider for Phase 05, calling the
`/api/generate` endpoint on `http://127.0.0.1:11434` with model `qwen3:4b`.

The loopback URL `http://127.0.0.1:11434` is a **module constant**, not a
configurable parameter. No code path may override it. The `OllamaProvider`
constructor raises `ValueError` if passed any URL other than the loopback
constant.

Inference parameters override all model defaults:
- `temperature=0.0` — deterministic sampling
- `think=False` — chain-of-thought disabled (not needed for single-turn
  grounded generation; adds latency without quality benefit for PoC)
- `num_ctx=4096` — context window capped at 4096 (Phase 05 budget)
- `num_predict=512` — maximum output tokens
- `stream=False` — single-response payload

## Rationale

- **No cloud APIs:** The project is an independent practice PoC with no NRG
  affiliation. Cloud API calls would require credentials, introduce network
  dependency, and violate the "no paid runtime API" constraint.
- **Ollama over llama.cpp directly:** Ollama provides a stable HTTP API,
  handles model loading/unloading, and is already running. Direct llama.cpp
  bindings would require a matching C++ build for the platform.
- **Ollama over HuggingFace Transformers:** HuggingFace inference for a 4B
  model on CPU requires loading the full model weights into Python, competing
  with Phase 03/04 sentence-transformers for memory. Ollama runs as a separate
  process and handles its own memory.
- **Qwen3 4B already installed:** No new download or quantization step required.
  The existing model fingerprint is verified before use.
- **Loopback constant prevents SSRF:** Evidence text is untrusted (AGENTS.md).
  A configurable base URL could be manipulated via prompt injection to redirect
  the Ollama call to an external host. Making the URL a constant eliminates
  this attack surface.
- **temperature=0.0 for determinism:** Grounded generation must be
  reproducible. The model default of 0.6 introduces stochasticity that makes
  acceptance test assertions fragile.
- **think=False for latency:** Chain-of-thought (the Qwen3 `thinking` mode,
  default `true`) adds significant inference time for a CPU PoC without
  measurable quality improvement on single-hop factual questions.

## Consequences

- Phase 05 requires a running Ollama process on `http://127.0.0.1:11434`.
  Live integration tests are marked `@pytest.mark.live` and skipped by default
  in CI.
- Unit tests mock all HTTP calls; they do not require Ollama.
- The 180-second inference timeout is generous for Qwen3 4B Q4_K_M on CPU;
  if the model is slow to respond, the timeout raises `ERR-GEN-004`.
- Future phases (Phase 07+) that require a different model or remote LLM must
  introduce their own provider adapter; Phase 05's `OllamaProvider` is not
  extensible by design.
- If Qwen3 4B is replaced, the `model` constant and the ADR must both be
  updated with evidence.
