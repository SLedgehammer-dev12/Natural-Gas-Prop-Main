# Multi-Agent Orchestration & Lifecycle Rules

## Specialist Personas
Four specialist personas are available for invocation:
- **`code-reviewer`** (`.agents/agents/code-reviewer.md`): Senior Staff Engineer conducting 5-axis review (correctness, readability, architecture, security, performance).
- **`security-auditor`** (`.agents/agents/security-auditor.md`): Security Engineer for vulnerability detection, OWASP, secrets, and auth auditing.
- **`test-engineer`** (`.agents/agents/test-engineer.md`): QA Lead for test strategy, coverage gaps, and Prove-It pattern (red -> green).
- **`web-performance-auditor`** (`.agents/agents/web-performance-auditor.md`): Performance Engineer for runtime, memory, and network auditing.

## 6-Phase Engineering Pipeline
Follow the sequence:
1. `DEFINE` (`/spec`): Spec-driven development, measurable requirements.
2. `PLAN` (`/plan`): Task breakdown with Ponytail YAGNI pruning gate.
3. `BUILD` (`/build`): Incremental implementation with isolated commits.
4. `VERIFY` (`/test`): Test-driven development and Prove-It bug reproduction.
5. `REVIEW` (`/review`): Five-axis review and security auditing.
6. `SHIP` (`/ship`): Pre-launch fan-out to `code-reviewer`, `security-auditor`, and `test-engineer` synthesizing a Go/No-Go decision and rollback plan.
