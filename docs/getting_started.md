# Getting Started

This guide helps you run ForgeMind locally as quickly as possible.

Use this order:

1. Install CLI core
2. Run a quick command check
3. (Optional) enable MCP server
4. (Optional) build VS Code extension

## Prerequisites

- Python 3.9+
- Node.js 18+ (for MCP server / extension)
- npm

## Quick start (all platforms)

From repository root:

```bash
pip install -e .
forgemind --help
```

Sanity check:

```bash
forgemind memory add --content "First ForgeMind memory" --importance useful --tags "setup"
forgemind memory list --limit 5
```

Configure agent instruction files:

```bash
forgemind instructions preview --workspace . --agents all
forgemind instructions apply --workspace . --agents all
```

## Windows setup

PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
forgemind --help
```

Optional full local validation:

```powershell
./scripts/local_deploy_test.ps1 -SkipInstall
```

## macOS setup

Terminal:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
forgemind --help
```

## Linux setup

Shell:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
forgemind --help
```

## Raspberry Pi setup (Debian / Raspberry Pi OS)

Recommended: Raspberry Pi OS 64-bit, Python 3.11+.

### 1) System packages

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip build-essential
```

### 2) Create env and install

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
pip install -e .
forgemind --help
```

### 3) Performance note for Pi

ForgeMind includes semantic embedding dependencies that can be slow on ARM devices.

- First run may download model assets.
- Context generation and semantic search will work, but may be slower than desktop.
- If memory is tight, increase swap temporarily before first model download/build.

### 4) Low-memory mode (2GB/4GB Pi)

If your Pi is memory-constrained, use this temporary setup during first install/warmup.

Set swap to 2GB:

```bash
sudo sed -i 's/^CONF_SWAPSIZE=.*/CONF_SWAPSIZE=2048/' /etc/dphys-swapfile
sudo systemctl restart dphys-swapfile
free -h
```

Warm up ForgeMind once to populate caches:

```bash
forgemind memory add --content "Pi warmup memory" --importance useful --tags "pi,warmup"
forgemind context --task "Warm up context pipeline" --agent copilot --max-tokens 2000
```

After warmup, optionally reduce swap again (for SD card longevity):

```bash
sudo sed -i 's/^CONF_SWAPSIZE=.*/CONF_SWAPSIZE=100/' /etc/dphys-swapfile
sudo systemctl restart dphys-swapfile
free -h
```

Stability tips:

- Keep at least 1–2 GB free storage for caches and package builds.
- Prefer wired Ethernet during first model download.
- If the device starts thrashing, reduce concurrent workloads and rerun with smaller `--max-tokens` first.

## Optional MCP server setup

```bash
cd mcp_server
npm install
npm run build
npm test
```

## Optional VS Code extension setup

```bash
cd vscode_extension
npm install
npm run compile
npm test
```

Package a local `.vsix`:

```bash
npm run package
```

## Common issues

- **`forgemind: command not found`**
  - Activate your virtual environment, or reinstall with `pip install -e .`.

- **Wrong Python selected**
  - Use an explicit interpreter path or version-specific launcher (for example, `py -3.12` on Windows).

- **Slow first semantic search/context run**
  - Expected on first run due to embedding/model warmup.
