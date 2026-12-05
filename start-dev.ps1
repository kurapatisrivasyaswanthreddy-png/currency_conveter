# GlobeTax: start backend + frontend on Windows.
# Usage (from the globetax folder):   .\start-dev.ps1
# First run installs everything; later runs just start the servers.

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

# --- Backend setup ---------------------------------------------------------
$backend = Join-Path $root "backend"
$py = Join-Path $backend ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv (Join-Path $backend ".venv")
    & $py -m pip install --upgrade pip
    & $py -m pip install -r (Join-Path $backend "requirements-dev.txt")
}

# --- Frontend setup --------------------------------------------------------
$frontend = Join-Path $root "frontend"
if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Host "Installing frontend packages..." -ForegroundColor Cyan
    Push-Location $frontend; npm install; Pop-Location
}

# --- Start backend in its own window ---------------------------------------
Write-Host "Starting backend on http://127.0.0.1:8000 (new window)..." -ForegroundColor Cyan
Start-Process powershell -WorkingDirectory $backend -ArgumentList @(
    "-NoExit", "-Command", "& '$py' -m uvicorn app.main:app --reload --port 8000"
)

# --- Start frontend here ---------------------------------------------------
Write-Host "Starting frontend. Open http://localhost:5173 in your browser." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the frontend; close the other window to stop the backend."
Push-Location $frontend
try { npm run dev } finally { Pop-Location }
