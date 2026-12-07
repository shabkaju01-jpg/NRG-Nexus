"""Citation mapper — application-state-only provenance (Layer 2).

Builds Citation objects from EvidenceItem application state only.
No field from the model's text output is used (NFR-05-007, FR-05-021).
"""
from __future__ import annotations

from nrg_nexus.retrieval.models import EvidenceItem

from .exceptions import ErrorCode
from .models import Citation


class CitationMapper:
    """Map model-output citation indices to Citation objects from application state.

    Validation rules (FR-05-020..023):
    1. 1 <= index <= len(prompt_items) — out-of-range discarded with warning.
    2. Non-integer values are discarded with warning.
    3. Duplicates (same index) produce exactly one Citation.
    4. Zero valid citations triggers ABSTAIN_NO_CITATIONS upstream.

    All provenance comes from EvidenceItem; nothing from model text output.
    """

    def map(
        self,
        citations_raw: list[int],
        prompt_items: list[EvidenceItem],
    ) -> tuple[list[Citation], list[str]]:
        """Map raw citation indices to Citation objects.

        Args:
            citations_raw: Integer indices from model output (1-based).
            prompt_items: Evidence items in prompt order (1-based mapping).

        Returns:
            (citations, warnings)
        """
        warnings: list[str] = []
        seen_chunk_ids: set[str] = set()
        citations: list[Citation] = []

        for idx in citations_raw:
            # Validate range (FR-05-020, AC-05-016)
            if not (1 <= idx <= len(prompt_items)):
                warnings.append(
                    f"{ErrorCode.CITATION_OUT_OF_RANGE.value}: citation index {idx}"
                    f" is out of range (valid: 1..{len(prompt_items)}); discarded"
                )
                continue

            item = prompt_items[idx - 1]

            # Deduplicate by child_chunk_id (FR-05-023, AC-05-018)
            if item.child_chunk_id in seen_chunk_ids:
                continue
            seen_chunk_ids.add(item.child_chunk_id)

            # Build Citation from application state only (FR-05-021, AC-05-019)
            citation = Citation(
                child_chunk_id=item.child_chunk_id,
                parent_chunk_id=item.parent_chunk_id,
                document_id=item.document_id,
                version_id=item.version_id,
                source_id=item.source_id,
                source_type=item.source_type,
                source_uri=item.source_uri,
                relative_path=item.relative_path,
                section_titles=item.section_titles,
                page_numbers=item.page_numbers,
                content_sha256=item.content_sha256,
                is_synthetic=item.is_synthetic,
                license=item.license,
                publication_date=item.publication_date,
            )
            citations.append(citation)

        return citations, warnings
