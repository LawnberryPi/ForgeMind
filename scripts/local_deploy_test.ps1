param(
    [switch]$SkipInstall,
    [string]$PythonExe = "",
    [switch]$PackageExtension
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

function Resolve-Python {
    param([string]$Preferred)

    if ($Preferred -and (Test-Path $Preferred)) {
        return (Resolve-Path $Preferred).Path
    }

    $candidates = @(
        "C:\Users\Aaron\AppData\Roaming\Python\Python312\python.exe"
    )

    foreach ($candidate in $candidates) {
        try {
            & $candidate -c "import sys; print(sys.executable)" | Out-Null
            return $candidate
        }
        catch {
            continue
        }
    }

    try {
        & py -3.12 -c "import sys; print(sys.executable)" | Out-Null
        return "py -3.12"
    }
    catch {
        # fall through to failure
    }

    throw "No usable Python runtime found. Pass -PythonExe with a valid Python path."
}

function Resolve-Pytest {
    $pytestExe = "C:\Users\Aaron\AppData\Roaming\Python\Python312\Scripts\pytest.exe"
    if (Test-Path $pytestExe) {
        return (Resolve-Path $pytestExe).Path
    }

    return "py -3.12 -m pytest"
}

function Invoke-Python {
    param(
        [string]$Runner,
        [string[]]$Args
    )

    if ($Runner -eq "py -3.12") {
        & py -3.12 @Args
    }
    else {
        & $Runner @Args
    }

    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed: $Runner $($Args -join ' ')"
    }
}

function Invoke-Pytest {
    param([string]$Runner, [string[]]$Args)

    if ($Runner -like "py -3.12 -m pytest") {
        & py -3.12 -m pytest @Args
    }
    else {
        & $Runner @Args
    }

    if ($LASTEXITCODE -ne 0) {
        throw "Pytest command failed: $Runner $($Args -join ' ')"
    }
}

Write-Host "== ForgeMind local deploy test ==" -ForegroundColor Cyan
$pythonRunner = Resolve-Python -Preferred $PythonExe
$pytestRunner = Resolve-Pytest
Write-Host "Using Python runner: $pythonRunner" -ForegroundColor DarkCyan
Write-Host "Using pytest runner: $pytestRunner" -ForegroundColor DarkCyan

Push-Location $root
try {
    if (-not $SkipInstall) {
        Write-Host "[1/6] Installing Python package (editable, dev extras)..." -ForegroundColor Yellow
        Invoke-Python -Runner $pythonRunner -Args @("-m", "pip", "install", "-e", ".[dev]")

        Write-Host "[2/6] Installing MCP server dependencies..." -ForegroundColor Yellow
        Push-Location "$root\mcp_server"
        npm install
        if ($LASTEXITCODE -ne 0) { throw "npm install failed in mcp_server" }
        Pop-Location

        Write-Host "[3/6] Installing VS Code extension dependencies..." -ForegroundColor Yellow
        Push-Location "$root\vscode_extension"
        npm install
        if ($LASTEXITCODE -ne 0) { throw "npm install failed in vscode_extension" }
        Pop-Location
    }

    Write-Host "[4/6] Running Python core tests..." -ForegroundColor Yellow
    Invoke-Pytest -Runner $pytestRunner -Args @("forgemind_core/tests/", "-q")

    Write-Host "[5/6] Running MCP server tests + build..." -ForegroundColor Yellow
    Push-Location "$root\mcp_server"
    npm test
    if ($LASTEXITCODE -ne 0) { throw "npm test failed in mcp_server" }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm run build failed in mcp_server" }
    Pop-Location

    Write-Host "[6/6] Running VS Code extension compile + tests..." -ForegroundColor Yellow
    Push-Location "$root\vscode_extension"
    npm run compile
    if ($LASTEXITCODE -ne 0) { throw "npm run compile failed in vscode_extension" }
    npm test
    if ($LASTEXITCODE -ne 0) { throw "npm test failed in vscode_extension" }

    if ($PackageExtension) {
        Write-Host "Packaging VS Code extension (.vsix)..." -ForegroundColor Yellow
        npx --yes @vscode/vsce package --allow-missing-repository
        if ($LASTEXITCODE -ne 0) {
            throw "VS Code extension packaging failed"
        }
    }

    Pop-Location

    Write-Host "" 
    Write-Host "Local deployment validation complete." -ForegroundColor Green
    Write-Host "Next: run VS Code extension host (F5 in vscode_extension) or install generated .vsix if packaged." -ForegroundColor Green
}
finally {
    Pop-Location
}
