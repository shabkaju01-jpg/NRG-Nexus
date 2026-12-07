"""Parent context expansion with token budget enforcement."""
from nrg_nexus.indexing.embeddings.sentence_transformer import SnapshotTokenizer
from nrg_nexus.indexing.models import ParentChunk

from .registry_adapter import IndexingRegistryReader


class ParentContextExpander:
    def __init__(
        self,
        registry: IndexingRegistryReader,
        tokenizer: SnapshotTokenizer,
        budget: int = 2000,
    ) -> None:
        self._registry = registry
        self._tokenizer = tokenizer
        self._budget = budget

    def expand(
        self,
        fused: list[tuple[str, float, int | None, int | None]],
        generation_id: str,
    ) -> dict[str, str]:
        """Return mapping child_chunk_id -> parent_text.

        Steps:
        1. Resolve child->parent_chunk_id from the registry in bulk.
        2. Collect unique parent_chunk_ids in descending RRF score order
           (determines which parent is included first when budget is tight).
        3. Load each unique parent once; sort the loaded parents by their
           sequence_number before enforcing the token budget — this satisfies
           FR-04-025 which requires parents to be presented in document order.
        4. Map each child back to its parent text (included parents only).
        """
        # Step 1: bulk child->parent map
        child_ids = [item[0] for item in fused]
        child_parent_map = self._registry.get_child_parent_map(generation_id, child_ids)

        # Step 2: collect child->parent pairs in RRF score order; track
        # unique parent_chunk_ids to load (first-seen order = highest-RRF first)
        child_to_parent: dict[str, str] = {}
        parent_sequence: list[tuple[str, str]] = []   # (child_id, parent_id)
        seen_parent_ids: list[str] = []               # unique parents, RRF order

        for child_id, _score, _dr, _sr in fused:
            parent_id = child_parent_map.get(child_id)
            if parent_id is None:
                continue
            child_to_parent[child_id] = parent_id
            parent_sequence.append((child_id, parent_id))
            if parent_id not in seen_parent_ids:
                seen_parent_ids.append(parent_id)

        # Step 3: load unique parents and sort by sequence_number (FR-04-025)
        parent_chunks: dict[str, ParentChunk] = {}
        for parent_id in seen_parent_ids:
            try:
                payload = self._registry.get_parent_chunk_payload(
                    generation_id, parent_id
                )
                parent_chunks[parent_id] = ParentChunk.model_validate_json(payload)
            except Exception:
                pass  # missing parent — skip; child will get no context

        # Sort by sequence_number so context is presented in document order
        sorted_parent_ids = sorted(
            parent_chunks.keys(),
            key=lambda pid: parent_chunks[pid].sequence_number,
        )

        # Enforce token budget in document order; stop when budget exceeded
        seen_parents: dict[str, str] = {}  # parent_id -> text (included only)
        cumulative_tokens = 0
        for parent_id in sorted_parent_ids:
            parent = parent_chunks[parent_id]
            token_count = self._tokenizer.count(parent.text)
            if cumulative_tokens + token_count > self._budget:
                break
            seen_parents[parent_id] = parent.text
            cumulative_tokens += token_count

        # Step 4: build child_chunk_id -> parent_text for included parents only
        result: dict[str, str] = {}
        for child_id, parent_id in parent_sequence:
            if parent_id in seen_parents:
                result[child_id] = seen_parents[parent_id]

        return result
