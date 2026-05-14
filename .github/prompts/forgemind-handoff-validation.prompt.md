---
mode: ask
description: Validate whether a ForgeMind handoff summary is sufficient for safe implementation
---

Evaluate a handoff summary and decide if the next agent can proceed without high risk.

## Goal

Determine handoff quality using ForgeMind’s "minimum high-value context necessary" principle.

## Required references

Use these docs as source-of-truth and **link, don’t duplicate**:

- [README](../../README.md)
- [Context Optimization](../../docs/context_optimization.md)
- [Context Bundle Ranking](../../docs/context_bundle_ranking.md)
- [Relevance Scoring](../../docs/relevance_scoring.md)
- [Token Budgeting](../../docs/token_budgeting.md)

## Validation checklist

Assess whether the handoff includes:

1. Clear current objective
2. Accurate state (done / in-progress / blocked)
3. Key decisions and architecture constraints
4. Files changed/touched with enough specificity
5. Open risks and unknowns
6. Concrete next actions
7. Minimal noise (no stale or duplicated context)

## Decision rubric

Return one decision:

- **PASS**: safe to proceed
- **PASS_WITH_GAPS**: can proceed, but gaps should be filled soon
- **FAIL**: unsafe to proceed; missing critical context

## Output format

Return exactly these sections:

1. **Decision** (`PASS`, `PASS_WITH_GAPS`, or `FAIL`)
2. **Confidence** (High / Medium / Low)
3. **Coverage by checklist** (7 items; each: ✅ / ⚠️ / ❌ + one-line note)
4. **Critical gaps** (only blocking items)
5. **Suggested fixes** (prioritized, concise)
6. **Go-forward recommendation** (proceed now, proceed with safeguards, or stop and request context)

## Constraints

- Be concise and actionable.
- Prioritize Tier 1 critical context over supplemental detail.
- Penalize verbosity that hides missing essentials.
- Do not invent missing facts; explicitly mark unknowns.
