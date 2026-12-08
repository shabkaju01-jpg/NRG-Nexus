# Spec gate closed with unresolved findings (user decision)

The spec-loop repeat ended by user decision ("proceed to implementation with these findings recorded as unresolved") after 2 iterations. The final spec-review verdict remains CHANGES_REQUESTED. Recorded verdicts and downstream checks are unchanged.

## Unresolved findings (from spec-review.md, revision 2 review)

- MEDIUM (blocking): docs/TECHNICAL_DEBT.md TD-022 still carries the false claim that providers/ollama.py passes think=False at the top level, and the spec does not require correcting that entry, contradicting the corrected D-08 finding. The fix: new AC-S47 (TD-022 entry must be corrected to reflect that both adapters nest think inside options and diverge on /api/generate vs /api/chat, and the consolidation guidance), a verification-map row, and a D-09 range fix.
- NIT: effective_context_limit values undefined.
- NIT: AC-S46 timeout-remediation ambiguity.
- NIT: D-09 AC-range inconsistency.
- NIT: missing conservative default for the evaluation split-design decision.

## Disposition

The implementation phase must treat these as work items: fold the TD-022 documentation correction into P05-04 (and apply the D-09 range fix and the conservative split-design default as part of the evaluation/verification work). Do not silently mark these as resolved by conformance; they are resolved only when the edits land and are evidenced.
