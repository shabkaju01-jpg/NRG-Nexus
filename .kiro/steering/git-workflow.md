---
inclusion: manual
---
# git-workflow
Kiro owns branch, commit, push and PR; no merge or force push.
Integration branch: `develop` (default). Create phase branches from latest `origin/develop` (pull first); raise phase PRs against `develop`. `main` receives release merges from `develop` (owner-approved only).
Before work, inspect applicable specification. Record deviations and evidence in phase handoff.

