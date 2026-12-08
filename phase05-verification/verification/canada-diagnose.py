from pathlib import Path
from nrg_nexus.generation.budget import select_prompt
from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.generation.parser import ResponseParser
from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.retrieval.config import RetrievalConfig
from nrg_nexus.retrieval.models import RetrievalFilters, RetrievalRequest
from nrg_nexus.retrieval.service import RetrievalService

query = "What does availability_mwh mean in the Canadian electricity benchmark?"
retrieval = RetrievalService(Path.cwd(), RetrievalConfig()).retrieve(
    RetrievalRequest(query=query, filters=RetrievalFilters(source_type=SourceType.EXTERNAL_MARKET))
)
items, prompt, bound, _ = select_prompt(query, retrieval.evidence, GenerationConfig())
reply = OllamaProvider().generate(prompt)
answer, citations, _, _ = ResponseParser().parse(reply["response"])
print("estimated", bound, "evaluated", reply["prompt_eval_count"], "indexes", citations, "answered", answer is not None)
if answer and citations:
    context = items[citations[0] - 1].context_text
    cells = [cell.strip() for line in context.splitlines() for cell in line.strip().split("|")]
    print("exact cell", answer in cells, "casefold cell", answer.casefold() in [c.casefold() for c in cells])
    print("contains full answer", answer in context, "matches target definition",
          answer == "Published electricity available for use in MWh, not direct customer demand.")
