# Token Budgeting

## Goal

Efficiently allocate context within constrained token limits.

## Inputs

- task description
- agent type
- max token budget
- current project state
- recent activity

## Allocation Strategy

### Example

Budget: 8000 tokens

```text
Critical Context      2500
Relevant Issues       1500
Architecture Notes    1500
Commands               500
Recent Diffs          1000
Fallback Reserve      1000
```

## Agent-Specific Optimization

### Copilot

Prefer:
- concise implementation guidance
- nearby file context
- relevant commands

### Claude Code

Prefer:
- architecture reasoning
- debugging history
- broader summaries

### Codex

Prefer:
- system-level architecture
- file maps
- implementation constraints

## Budget Enforcement

If context exceeds budget:

1. remove stale supplemental items
2. compress session history
3. summarize logs
4. trim duplicate information
5. shorten low-relevance notes

## Context Quality Metrics

Track:

- usefulness
- retrieval frequency
- successful task completion correlation
- user overrides
