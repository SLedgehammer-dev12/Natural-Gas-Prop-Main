---
description: Orchestrate end-to-end feature or bugfix lifecycle (spec -> plan -> build -> test -> review -> ship) with Ponytail YAGNI pruning
---

Execute the unified multi-agent development lifecycle for the user's task:

1. **DEFINE (`/spec`)**: Invoke `spec-driven-development` to clarify requirements, constraints, and non-goals.
2. **PLAN (`/plan`)**: Invoke `planning-and-task-breakdown`. Apply Ponytail YAGNI pruning: eliminate any task or abstraction that is not strictly required.
3. **BUILD (`/build`)**: Invoke `incremental-implementation` and implement tasks one-by-one with isolated commits.
4. **VERIFY (`/test`)**: Invoke `test-driven-development` and `test-engineer`. For bugs, prove with a failing test before fixing.
5. **REVIEW (`/review`)**: Run a five-axis review using `code-reviewer` and `security-auditor`. Check that code remains minimal and unbloated.
6. **SHIP (`/ship`)**: Fan out to `code-reviewer`, `security-auditor`, and `test-engineer` for pre-launch sign-off and rollback readiness.
