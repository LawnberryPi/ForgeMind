---
applyTo: "**/*.md"
---

# ForgeMind docs style guidance

Follow this style when creating or editing documentation in this repository.

## Core principles

- Be concise, actionable, and high-signal.
- Prefer **link, don’t embed** when content already exists elsewhere in the repo.
- Optimize for minimal context required to be useful.

## Recommended structure

Use this progression when applicable:

1. Goal or Purpose
2. Problem or Context
3. Approach or Workflow
4. Constraints / Guardrails
5. Failure Modes / Pitfalls
6. Example(s)

## Writing conventions

- Use short sections and bullet lists over long prose.
- Use explicit priority/ranking where decisions are ordered.
- Prefer concrete examples (commands, formulas, diff-style snippets) over abstract phrasing.
- Name assumptions and unknowns explicitly.
- Avoid repeating the same definition across documents.

## Repo-specific alignment

- Keep language consistent with the ForgeMind principle: **minimum high-value context necessary**.
- Preserve subsystem boundary wording from `README.md`.
- For context strategies, align with:
  - `docs/context_optimization.md`
  - `docs/context_bundle_ranking.md`
  - `docs/relevance_scoring.md`
  - `docs/token_budgeting.md`
