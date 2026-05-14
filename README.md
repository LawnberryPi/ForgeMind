# ForgeMind

ForgeMind is a local-first memory and context engine for AI coding workflows.

It helps you keep durable engineering memory, generate focused context bundles, and reduce token waste across tools like Copilot, Claude Code, Cursor, and other MCP-compatible clients.

## What you can do with ForgeMind

- Save project memories (`bugs`, `decisions`, `patterns`, `pitfalls`)
- Search memory semantically and by tags
- Generate token-budgeted context bundles for a task
- Track session history and usage patterns
- Update AI agent instruction files with ForgeMind workflow guidance
- Use it from:
  - CLI (`forgemind`)
  - MCP server (`mcp_server`)
  - VS Code extension (`vscode_extension`)

## Prerequisites

- Python 3.9+
- Node.js 18+
- npm
- (Optional) VS Code for extension usage

## Installation

### 1) Install ForgeMind CLI

From the repository root:

```bash
pip install -e .
```

For development/testing tools:

```bash
pip install -e ".[dev]"
```

Verify install:

```bash
forgemind --help
```

### 2) Install MCP server dependencies (optional)

```bash
cd mcp_server
npm install
npm run build
```

### 3) Install VS Code extension dependencies (optional)

```bash
cd vscode_extension
npm install
npm run compile
```

To create a local installable extension package (`.vsix`):

```bash
npm run package
```

## Quickstart (CLI)

### Add a memory

```bash
forgemind memory add --content "Fix websocket reconnect bug" --importance critical --tags "websocket,bug"
```

### List memories

```bash
forgemind memory list --limit 20
```

### Search memories

```bash
forgemind memory search --query "websocket reconnect"
```

### Generate a context bundle

```bash
forgemind context --task "Implement retry middleware" --agent copilot --max-tokens 8000
```

### Session lifecycle

```bash
forgemind session start --agent copilot
forgemind session history --limit 10
forgemind session end --summary "Completed retry middleware rollout"
```

### Stats

```bash
forgemind stats
```

### Manage agent instruction files

Preview changes:

```bash
forgemind instructions preview --workspace . --agents all
```

Apply managed instruction blocks:

```bash
forgemind instructions apply --workspace . --agents copilot,claude,cursor,codex
```

Rollback from backups:

```bash
forgemind instructions rollback --workspace . --agents all
```

Default targets include:

- `AGENTS.md`
- `CLAUDE.md`
- `.github/copilot-instructions.md`
- `.cursor/rules/forgemind.mdc`
- existing `.github/instructions/**/*.instructions.md`

## MCP server usage

ForgeMind MCP exposes these tools:

- `memory_add`
- `memory_list`
- `memory_search`
- `context_generate`
- `session_start`
- `session_end`
- `session_history`
- `stats`
- `instructions_preview`
- `instructions_apply`
- `instructions_rollback`

Start/build from `mcp_server/` and configure your MCP client to launch the server entrypoint there.

## VS Code extension usage

After compiling/installing the extension:

1. Open the **ForgeMind** activity bar view.
2. Use **ForgeMind: Refresh Memory View**.
3. Use **ForgeMind: Preview Context Bundle** for task-specific context.
4. Use **ForgeMind: Copy Last Context Bundle** to paste into your agent prompt.

If CLI detection fails, set `forgemind.cliPath` in VS Code settings.

## One-command local validation

Use this to validate all components before local testing or demos:

```powershell
./scripts/local_deploy_test.ps1
```

Useful flags:

- `-SkipInstall`
- `-PythonExe <path>`
- `-PackageExtension`

## Documentation map

For deeper internals and optimization logic:

- [Getting Started](docs/getting_started.md)
- [Context Optimization](docs/context_optimization.md)
- [Context Bundle Ranking](docs/context_bundle_ranking.md)
- [Relevance Scoring](docs/relevance_scoring.md)
- [Token Budgeting](docs/token_budgeting.md)
