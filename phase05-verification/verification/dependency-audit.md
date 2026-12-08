# Dependency and transport checks

[Transport output](../evidence/security/transport-check.log) records a
real loopback Ollama request with a configured local proxy sentinel and
a local 302 response that the production opener refused to follow.
The same log records pip check. The fresh vulnerability scan remains
blocked by the no-network handoff and the absence of a current offline
advisory database. A dependency consistency check is independent of the
vulnerability scan.

[Package inventory and historical comparison](../evidence/security/audit-comparison.log) reports the earlier ChromaDB exceptions and three packages without a matching audited version. This is a historical comparison. Fresh advisory status remains unverified.
