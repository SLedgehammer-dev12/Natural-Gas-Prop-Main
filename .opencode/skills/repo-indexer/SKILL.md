---
name: repo-indexer
description: "Repository indexing, structural mapping, dependency graphing, change hotspot detection, and token-efficient context summarization for AI-assisted development workflows. Use when scanning repositories, mapping entry points, analyzing internal/external dependencies, checking staleness of indexes, or generating PROJECT_INDEX.md and PROJECT_INDEX.json."
license: Proprietary
metadata:
  author: Antigravity / Kompresör Pompa
  version: "1.0.0"
---

# Repository Indexer Skill

Expert skill for structural mapping, dependency graphing, change hotspot detection, and token-efficient context summarization for AI-assisted development workflows.

## Pipeline Overview

```
1. Freshness Detection ──> 2. Structure Scan ──> 3. Entry Point & Boundary Mapping
                                                             │
6. Validate & Publish <── 5. Generate Index <── 4. Dependency & Risk Analysis
```

## When to Use This Skill

- ✅ Generating or updating `PROJECT_INDEX.md` and `PROJECT_INDEX.json`
- ✅ Scanning codebase directory trees across source, tests, config, docs, and scripts
- ✅ Mapping application entry points, CLI commands, and module interfaces
- ✅ Graphing internal module imports, fan-in/fan-out, and instability metrics
- ✅ Auditing external dependencies, version constraints, and licenses
- ✅ Detecting git change hotspots, file churn, and co-change coupling clusters
- ✅ Assessing codebase staleness, technical debt, and bus-factor risks
- ✅ Providing token-efficient hierarchical codebase summaries for LLMs (<2000 tokens)

## Standard Execution Workflow

### 1. Freshness Check
Check existing index files and git drift:
```bash
# Check if index exists and inspect last update
ls -la PROJECT_INDEX.*
git log -n 5 --oneline
# Count commits since last index
git rev-list --count HEAD
```

### 2. Repository Census & Directory Classification
```bash
# Count tracked files and analyze extensions
git ls-files | wc -l
# List directory hierarchy with file counts
git ls-files | awk -F/ '{print $1}' | sort | uniq -c | sort -nr
```

### 3. Internal Dependency Graphing & Cycle Detection
Parse Python AST to extract internal and external dependencies, calculate Fan-In, Fan-Out, and Instability ($I = \frac{\text{Fan-Out}}{\text{Fan-In} + \text{Fan-Out}}$):
```bash
python3 -c "
import ast, os
# AST-based dependency graph and cycle analysis
"
```

### 4. Git Churn & Hotspot Analysis
Extract file modification frequencies and co-commit patterns:
```bash
git log --pretty=format: --name-only | sed '/^$/d' | sort | uniq -c | sort -nr | head -25
```

### 5. Index Generation
Generate two synchronized artifacts:
- `PROJECT_INDEX.md`: Human-readable markdown with clear sections, visual trees, and tables.
- `PROJECT_INDEX.json`: Schema-conforming structured JSON for programmatic ingestion by AI agents.

### 6. Validation Checklist
- All referenced paths resolve to valid files.
- JSON is valid and conforms to schema.
- No sensitive data (API keys, secrets, private tokens) is present.
- Freshness metadata (commit hash, timestamp, score) is accurate.
