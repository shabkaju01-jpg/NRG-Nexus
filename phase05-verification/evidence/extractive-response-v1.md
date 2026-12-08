# Extractive response contract, version 1

A delivered answer consists of one complete sentence or Markdown table
cell from the evidence actually sent to the model, with one deduplicated
citation resolved to the selected evidence and rechecked against the
authoritative registries. Whitespace may be normalized for comparison.
Synthetic extracts carry the application-supplied synthetic attribution.
The validator checks attribution and exact textual support. Query relevance
is assessed during evaluation and exact extraction cannot establish source
truth. Invalid envelopes and unsupported extracts prevent answer delivery.

The Markdown cell change addresses the indexed Canadian dictionary
definition. The live replay independently found the exact complete
definition in the cited cell. Targeted tests cover intact cells, omitted
qualifiers, and changed energy units. See verification/canada-diagnose.log,
verification/canada-final.log and verification/final-regression.log for
commands, exits and results.
