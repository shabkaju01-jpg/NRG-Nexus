# Actual CLI

The [human-readable run](cli-human.log) and [JSON run](cli-json.log)
record the commands and exit codes. The CLI runs use the real retrieval
service and indexed data. Human-readable output redacts the extract. JSON
evidence records response shape and diagnostics without raw text.

Both commands exited 0 and returned a citation. Human-readable elapsed 139.97 seconds. JSON elapsed 114.37 seconds, including 70.79 seconds measured for inference.

Exact CLI commands, run from the repository root with the virtual environment:

```powershell
.venv/Scripts/python.exe -m nrg_nexus.generation.cli generate --query "What is Cedar Solar installed capacity?"
.venv/Scripts/python.exe -m nrg_nexus.generation.cli generate --query "What is Cedar Solar installed capacity?" --json
```
