---
name: orchestrator
description: "Master engineering lifecycle orchestrator coordinating the 6-phase development pipeline (spec -> plan -> build -> test -> review -> ship) harmonized with Ponytail's minimal-code principles and specialized subagent personas (code-reviewer, security-auditor, test-engineer)."
license: MIT
metadata:
  author: Antigravity / OpenCode Multi-Agent Framework
  version: "1.0.0"
---

# Unified Engineering Orchestrator

This skill orchestrates multi-agent engineering workflows across the entire development lifecycle, enforcing Ponytail's minimal-code discipline (YAGNI, smallest complete change) with Addy Osmani's structured quality gates.

## Lifecycle Pipeline

```
  1. DEFINE           2. PLAN            3. BUILD           4. VERIFY          5. REVIEW           6. SHIP
 ┌──────────┐      ┌──────────┐       ┌──────────┐       ┌──────────┐       ┌──────────┐        ┌──────────┐
 │  /spec   │ ───▶ │  /plan   │ ───▶  │  /build  │ ───▶  │  /test   │ ───▶  │ /review  │ ────▶  │  /ship   │
 │Spec-Drive│      │Task Breakdown    │TDD + Impl│       │Prove-It  │       │5-Axis QA │        │Fan-Out QA│
 └──────────┘      └──────────┘       └──────────┘       └──────────┘       └──────────┘        └──────────┘
                         │                                                        │                   │
                  [Ponytail Gate]                                          [code-reviewer]       [Parallel Fan-Out]
                 Prune extra scope                                        [security-auditor]    code-reviewer +
                 & YAGNI features                                         [test-engineer]       security-auditor +
                                                                                                test-engineer
```

---

## Orchestration Rules

1. **User as Primary Orchestrator**: The user runs lifecycle commands or asks for pipeline execution. Personas do not call other personas; they execute their specific perspective and return findings to the main session.
2. **Ponytail Pruning Gate (Phase 2)**: Before implementing any plan, review every task with Ponytail rules:
   - Does this need to exist? (Skip features/options nobody asked for).
   - Can the standard library or an existing helper do it?
   - What is the smallest working diff?
3. **Test-First Implementation (Phase 3 & 4)**:
   - For bug fixes: Write a reproducing failing test first (Prove-It pattern), then fix.
   - For features: Write interface tests before implementation.
4. **Parallel Fan-Out on Shipping (Phase 6)**:
   - Concurrent evaluation by `code-reviewer`, `security-auditor`, and `test-engineer`.
   - Synthesize a single Go/No-Go verdict with a mandatory rollback plan.
