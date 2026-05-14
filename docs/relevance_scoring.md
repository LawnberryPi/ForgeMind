# Relevance Scoring

## Purpose

Determine which memory items should appear in optimized context bundles.

## Scoring Factors

### Semantic Similarity

How closely memory matches the current task.

### Freshness

Recent memory is often more relevant.

### Importance

Critical architecture decisions rank higher.

### Reuse Frequency

Frequently reused memory is likely valuable.

### Agent Feedback

Agents or users may upvote/downvote memory usefulness.

## Formula

Example:

```text
final_score =
  semantic_similarity * 0.45 +
  importance * 0.25 +
  freshness * 0.15 +
  reuse_frequency * 0.15
```

Weights should be configurable.

## Memory Decay

Old low-value memory should gradually lose priority.

Critical architecture decisions should decay slowly or not at all.
