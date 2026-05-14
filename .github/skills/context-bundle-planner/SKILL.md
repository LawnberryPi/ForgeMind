# context-bundle-planner

Create a ranked, token-bounded context bundle for a specific engineering task in ForgeMind.

## When to use

Use this skill when a task needs high-signal context with strict token limits (implementation, debugging, code review, or handoff).

## Inputs

- Task description
- Token budget (if unknown, assume 8000)
- Target agent type (Copilot, Claude Code, Codex, or other)

## Required references (link, don’t duplicate)

- [Context Optimization](../../../docs/context_optimization.md)
- [Context Bundle Ranking](../../../docs/context_bundle_ranking.md)
- [Relevance Scoring](../../../docs/relevance_scoring.md)
- [Token Budgeting](../../../docs/token_budgeting.md)

## Workflow

1. Clarify task objective and desired output.
2. Retrieve candidate context items relevant to the task.
3. Score candidates using semantic similarity, importance, freshness, and reuse frequency.
4. Rank by value and apply priority order from the ranking doc.
5. Deduplicate and suppress stale or low-signal items.
6. Compress verbose entries (prefer summaries and diffs).
7. Allocate final bundle against token budget with tiering:
   - Tier 1: Critical
   - Tier 2: Relevant
   - Tier 3: Supplemental
8. Produce final bundle in requested format.

## Output contract

Return:

- `bundle_summary`: 3-8 bullets of what is included
- `included_items`: grouped by tier
- `excluded_items`: brief reasons (stale, duplicate, low relevance, over budget)
- `token_allocation`: per section and total
- `open_risks`: missing facts or uncertainty

## Guardrails

- Never dump large raw logs by default.
- Prefer diffs/summaries over full files when equivalent.
- Keep architecture constraints higher priority than transient debug notes.
- If budget is exceeded, trim Tier 3 first, then compress Tier 2.
