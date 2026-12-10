$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

# Single source of truth for the supported interpreter range lives in
# scripts/version_floor.py. It uses the standard library only, so it can run
# before the project virtual environment exists.
$PythonCmd = Get-Command python -ErrorAction Stop
& $PythonCmd.Source -B (Join-Path $Root "scripts\version_floor.py")
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.12 or 3.13 required; run 'python scripts\version_floor.py' for the detected version."
}

$SkipTests = $false
foreach ($arg in $args) {
    if ($arg -in @("-SkipTests", "--skip-tests")) { $SkipTests = $true }
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & $PythonCmd.Source -m venv .venv
}
$Py = Join-Path $Root ".venv\Scripts\python.exe"

& $Py -m pip install --disable-pip-version-check -r requirements.lock
if ($LASTEXITCODE -ne 0) { throw "Runtime dependency installation failed. Existing files were left in place; re-run after fixing the network or index." }

if (-not $SkipTests) {
    # The installer verifies itself, so the test tooling is installed here as
    # well. Runtime-only users can pass -SkipTests and install requirements.lock.
    & $Py -m pip install --disable-pip-version-check -r requirements-dev.lock
    if ($LASTEXITCODE -ne 0) { throw "Test dependency installation failed." }

    $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
    $env:PYTHONDONTWRITEBYTECODE = "1"
    $TempBase = Join-Path $env:TEMP ("Learning-Workflow-Install-" + [guid]::NewGuid().ToString("N"))
    & $Py -B -m pytest -q tests --basetemp $TempBase -p no:cacheprovider
    $TestExit = $LASTEXITCODE
    if (Test-Path $TempBase) { Remove-Item -LiteralPath $TempBase -Recurse -Force }
    if ($TestExit -ne 0) { throw "Test suite failed with exit code $TestExit" }
}

& $Py -m pip check
if ($LASTEXITCODE -ne 0) { throw "pip check failed" }
& $Py -B scripts\doctor.py
if ($LASTEXITCODE -ne 0) { throw "Environment doctor failed" }

Write-Host "Learning Workflow installation, dependency check and doctor completed successfully."
Write-Host "Next: read README.md, then load the root SKILL.md in your learning client."
Write-Host "Ask your agent to set up Learning Workflow; first-use preferences are optional and local."
