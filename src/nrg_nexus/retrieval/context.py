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

        Process candidates in descending rrf_score order (fused is already sorted).
        Deduplicate by parent_chunk_id. Stop adding parents when budget exceeded.
        Returns all child_chunk_id -> parent_text mappings (included parents only).
        """
        seen_parents: dict[str, str] = {}  # parent_chunk_id -> parent_text
        child_to_parent: dict[str, str] = {}  # child_chunk_id -> parent_chunk_id
        cumulative_tokens = 0

        # Load child->parent mapping in bulk
        child_ids = [item[0] for item in fused]
        child_parent_map = self._registry.get_child_parent_map(generation_id, child_ids)

        # Collect all unique parent_chunk_ids needed
        # Process in RRF score order (fused is sorted descending by score)
        parent_sequence: list[tuple[str, str]] = []  # (child_chunk_id, parent_chunk_id)
        for child_id, _score, _dr, _sr in fused:
            parent_id = child_parent_map.get(child_id)
            if parent_id is None:
                continue
            child_to_parent[child_id] = parent_id
            parent_sequence.append((child_id, parent_id))

        # Load parent texts in RRF order up to budget
        for child_id, parent_id in parent_sequence:
            if parent_id in seen_parents:
                # Already included
                continue
            try:
                payload = self._registry.get_parent_chunk_payload(
                    generation_id, parent_id
                )
                parent = ParentChunk.model_validate_json(payload)
            except Exception:
                continue

            token_count = self._tokenizer.count(parent.text)
            if cumulative_tokens + token_count > self._budget:
                # Budget exceeded; do not truncate, just stop
                break
            seen_parents[parent_id] = parent.text
            cumulative_tokens += token_count

        # Build result: child_chunk_id -> parent_text (only for included parents)
        result: dict[str, str] = {}
        for child_id, parent_id in parent_sequence:
            if parent_id in seen_parents:
                result[child_id] = seen_parents[parent_id]

        return result
