"""Phase 03 persistent index.

Use the SQLite active generation and active index entries to resolve the
collection, model fingerprint, parent context and child citation metadata.
Require a clean reconciliation and match each indexed version against the
current ingestion version. Query embeddings must match the recorded model
fingerprint and use 384 dimensions with cosine distance.
"""
