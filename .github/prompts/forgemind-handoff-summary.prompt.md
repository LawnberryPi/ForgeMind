---
mode: ask
description: Generate a concise cross-agent handoff summary for ForgeMind work sessions
---

Create a compact handoff summary that preserves continuity across AI coding agents.

## Goal

Capture only the minimum high-value context necessary for the next agent to continue work safely and quickly.

## Required references

Use these docs as source-of-truth and **link, don’t duplicate**:

- [README](../../README.md)
- [Context Optimization](../../docs/context_optimization.md)
- [Context Bundle Ranking](../../docs/context_bundle_ranking.md)
- [Relevance Scoring](../../docs/relevance_scoring.md)
- [Token Budgeting](../../docs/token_budgeting.md)

## Constraints

- Keep output concise, actionable, and low-noise.
- Prioritize Tier 1 (critical) context first, then Tier 2.
- Exclude stale, duplicated, or speculative details.
- Prefer summarized decisions and diffs over raw logs.
- Preserve subsystem boundary language from `README.md`.

## Output format

Return exactly these sections:

1. **Current objective**
2. **State snapshot** (what is done / in progress / blocked)
3. **Key decisions & constraints**
4. **Files changed / touched**
5. **Open risks & unknowns**
6. **Next 3 actions**
7. **Optional references** (repo links only)

## Length targets

- Target: 150-350 words
- Hard ceiling: 500 words unless user explicitly requests more detail

If critical information is missing, add a short "Missing context" note under **Open risks & unknowns**.
