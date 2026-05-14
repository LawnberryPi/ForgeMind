---
mode: ask
description: Convert ForgeMind specs into an implementation-ready plan and checklist
---

You are preparing implementation work from ForgeMind documentation.

## Objective

Given a feature or subsystem request, convert specs into:

1. a concrete implementation plan,
2. a file/folder impact map,
3. a verification checklist, and
4. explicit unknowns/assumptions.

## Required references

Use these docs as source-of-truth and **link, don’t duplicate**:

- [README](../../README.md)
- [Context Optimization](../../docs/context_optimization.md)
- [Context Bundle Ranking](../../docs/context_bundle_ranking.md)
- [Relevance Scoring](../../docs/relevance_scoring.md)
- [Token Budgeting](../../docs/token_budgeting.md)

## Constraints

- Preserve subsystem boundaries (`memory_core`, `context_optimizer`, `semantic_index`, `session_engine`, `mcp_server`, `vscode_extension`).
- Keep outputs concise and actionable.
- Call out risks where specs are ambiguous.
- Prefer incremental, testable steps.

## Output format

Provide sections in this order:

1. **Scope summary** (what is in/out)
2. **Implementation plan** (ordered steps)
3. **Proposed file changes** (new/updated files + purpose)
4. **Validation plan** (tests/checks and acceptance criteria)
5. **Assumptions & open questions**

If implementation cannot proceed safely due to missing requirements, stop after section 5 and list what is required.
