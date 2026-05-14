# Context Optimization

## Purpose

ForgeMind should minimize token usage while maximizing useful context delivery.

This subsystem is one of the core differentiators of ForgeMind.

## Problem

AI coding agents waste large amounts of tokens by:

- rereading unchanged architecture
- ingesting irrelevant logs
- repeating debugging work
- loading massive chat histories
- scanning unrelated files
- losing project continuity

## Goal

Deliver:

> the minimum high-value context necessary.

## Context Generation Pipeline

```text
User Task
   ↓
Task Understanding
   ↓
Memory Retrieval
   ↓
Relevance Scoring
   ↓
Token Budget Allocation
   ↓
Compression / Summarization
   ↓
Context Bundle Output
```

## Context Tiers

### Tier 1 — Critical

Always include:

- current project state
- architecture constraints
- active warnings
- current handoff
- critical decisions

### Tier 2 — Relevant

Include if token budget allows:

- related known issues
- relevant commands
- related modules
- recent session summaries

### Tier 3 — Supplemental

Only include if space remains:

- historical notes
- older debugging sessions
- superseded decisions

## Relevance Scoring

Each memory item receives:

```text
relevance_score
importance_score
freshness_score
reuse_frequency
```

Combined score determines inclusion priority.

## Diff-Based Context

Instead of injecting entire files:

```diff
Changed Since Last Session:
- websocket_manager.py
  Added reconnect backoff logic
```

This significantly reduces token usage.

## Context Compression

ForgeMind should summarize:

- verbose logs
- repetitive debugging sessions
- redundant architecture explanations
- repeated command attempts

into durable reusable memory.

## Output Modes

### Markdown Bundle

For Copilot Chat and Copilot CLI.

### JSON Context Pack

For MCP-enabled agents.

### Structured Semantic Pack

For future advanced orchestration.

## Context Cache

ForgeMind should cache:

- architecture summaries
- active issues
- current goals
- file maps

to accelerate repeated context generation.

## Token Analytics

ForgeMind should estimate:

- token savings
- compression ratios
- repeated debugging avoidance
- duplicate reasoning prevention

Example:

```text
Estimated Savings:
- 1.2M tokens avoided
- 38 duplicate explanations prevented
- 14 repeated debugging sessions avoided
```
