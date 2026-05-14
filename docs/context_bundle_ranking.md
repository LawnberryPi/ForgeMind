# Context Bundle Ranking

## Goal

Assemble the highest-value context bundle within a token budget.

## Ranking Stages

1. Retrieve candidate memory
2. Score memory
3. Group related memory
4. Remove duplicates
5. Compress verbose items
6. Allocate budget
7. Build final bundle

## Priority Order

1. Current state
2. Active warnings
3. Architecture constraints
4. Relevant decisions
5. Relevant known issues
6. Useful commands
7. Recent diffs
8. Historical summaries

## Compression Rules

Prefer:
- summaries over raw logs
- diffs over full files
- concise decisions over long conversations

Avoid:
- repeated explanations
- unrelated architecture
- stale debugging notes

## Failure Mode Prevention

ForgeMind should prevent:

- irrelevant context flooding
- token exhaustion
- duplicate memory injection
- stale architectural guidance
