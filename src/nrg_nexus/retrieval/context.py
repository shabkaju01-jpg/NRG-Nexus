"""Parent context expansion with token budget enforcement."""
from nrg_nexus.indexing.embeddings.sentence_transformer import SnapshotTokenizer
from nrg_nexus.indexing.models import ParentChunk

from .exceptions import ErrorCode, RetrievalError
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
    ) -> tuple[dict[str, str], list[str]]:
        """Return (child_chunk_id -> parent_text, warnings).

        ST04-08 integrity rules:
        - Missing parent raises RetrievalError(PARENT_MISSING) per child.
          In practice we collect these as warnings and exclude the child.
        - Parent document_id and version_id must match child's values.
          Cross-version parents are excluded and warned about.
        - Omitted context count (budget-exceeded) is reported in warnings.
        - child.text fallback is NOT applied here; callers decide.

        Steps:
        1. Resolve child->parent_chunk_id from the registry in bulk.
        2. Collect unique parent_chunk_ids in descending RRF score order.
        3. Load each unique parent once; sort by sequence_number (FR-04-025).
        4. Enforce token budget in document order.
        5. Map each child back to its parent text (included parents only).
        """
        warnings: list[str] = []

        # We need child metadata to validate cross-version parents
        child_ids = [item[0] for item in fused]

        # Build child metadata map (document_id, version_id) per child
        child_meta: dict[str, tuple[str, str]] = {}
        for child_id in child_ids:
            try:
                payload = self._registry.get_child_chunk_payload(
                    generation_id, child_id
                )
                from nrg_nexus.indexing.models import ChildChunk
                chunk = ChildChunk.model_validate_json(payload)
                child_meta[child_id] = (chunk.document_id, chunk.version_id)
            except Exception:
                # If we can't load child metadata, we can't validate cross-version
                child_meta[child_id] = ("", "")

        # Step 1: bulk child->parent map
        child_parent_map = self._registry.get_child_parent_map(generation_id, child_ids)

        # Step 2: collect child->parent pairs in RRF score order
        child_to_parent: dict[str, str] = {}
        parent_sequence: list[tuple[str, str]] = []
        seen_parent_ids: list[str] = []

        for child_id, _score, _dr, _sr in fused:
            parent_id = child_parent_map.get(child_id)
            if parent_id is None:
                # ST04-08: missing parent is an integrity warning, not silent skip
                warnings.append(
                    f"{ErrorCode.PARENT_MISSING}: child {child_id!r} has no parent"
                    f" in generation {generation_id!r}"
                )
                continue
            child_to_parent[child_id] = parent_id
            parent_sequence.append((child_id, parent_id))
            if parent_id not in seen_parent_ids:
                seen_parent_ids.append(parent_id)

        # Step 3: load unique parents and sort by sequence_number (FR-04-025)
        parent_chunks: dict[str, ParentChunk] = {}
        # Map parent_id -> set of child_ids that reference it (for version validation)
        parent_to_children: dict[str, list[str]] = {}
        for child_id, parent_id in parent_sequence:
            parent_to_children.setdefault(parent_id, []).append(child_id)

        for parent_id in seen_parent_ids:
            try:
                payload = self._registry.get_parent_chunk_payload(
                    generation_id, parent_id
                )
                parent = ParentChunk.model_validate_json(payload)

                # ST04-08: validate parent.document_id == child.document_id
                # and parent.version_id == child.version_id for all children
                cross_version = False
                for cid in parent_to_children.get(parent_id, []):
                    child_doc_id, child_ver_id = child_meta.get(cid, ("", ""))
                    if child_doc_id and (
                        parent.document_id != child_doc_id
                        or parent.version_id != child_ver_id
                    ):
                        warnings.append(
                            f"{ErrorCode.STALE_VERSION}: parent {parent_id!r}"
                            f" (doc={parent.document_id!r},"
                            f" ver={parent.version_id!r})"
                            f" does not match child {cid!r}"
                            f" (doc={child_doc_id!r}, ver={child_ver_id!r});"
                            f" excluding from context"
                        )
                        cross_version = True
                        break
                if cross_version:
                    continue

                parent_chunks[parent_id] = parent
            except RetrievalError as exc:
                if exc.code == ErrorCode.PARENT_MISSING:
                    warnings.append(
                        f"{ErrorCode.PARENT_MISSING}: parent {parent_id!r}"
                        f" not found in registry for generation {generation_id!r}"
                    )
                else:
                    warnings.append(
                        f"Parent load error for {parent_id!r}: {exc}"
                    )
            except Exception as exc:
                warnings.append(f"Parent load error for {parent_id!r}: {exc}")

        # Sort by sequence_number so context is presented in document order
        sorted_parent_ids = sorted(
            parent_chunks.keys(),
            key=lambda pid: parent_chunks[pid].sequence_number,
        )

        # Enforce token budget in document order; stop when budget exceeded
        seen_parents: dict[str, str] = {}
        cumulative_tokens = 0
        budget_omitted = 0

        for parent_id in sorted_parent_ids:
            parent = parent_chunks[parent_id]
            token_count = self._tokenizer.count(parent.text)
            if cumulative_tokens + token_count > self._budget:
                budget_omitted += 1
                continue
            seen_parents[parent_id] = parent.text
            cumulative_tokens += token_count

        if budget_omitted > 0:
            warnings.append(
                f"Parent expansion: {budget_omitted} parent(s) omitted due to"
                f" token budget ({self._budget})"
            )

        # Step 4: build child_chunk_id -> parent_text for included parents only
        result: dict[str, str] = {}
        for child_id, parent_id in parent_sequence:
            if parent_id in seen_parents:
                result[child_id] = seen_parents[parent_id]

        return result, warnings
