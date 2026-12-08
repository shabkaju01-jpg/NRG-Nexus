# Qwen3 prompt token evidence

The prompt is serialized with the application-owned raw Qwen chat wrapper.
The conservative count includes the complete UTF-8 bytes and four special
token slots. The actual-model Cedar probe estimated 960 and Ollama
reported 208 prompt tokens. See ../../verification/compare.log for the
commands and exits and ../../verification/cli-json.log for the indexed
CLI comparison.

Indexed Cedar CLI reported 1,055 tokens against a 3,119 bound. The indexed Canadian probe reported 747 against 3,224. See identity.log for the installed model, template and application wrapper fingerprints.
