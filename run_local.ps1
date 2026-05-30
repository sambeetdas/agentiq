# Starts the FastAPI backend and Angular frontend for local development.
# Assumes a Python virtual environment in .venv and Node/npm installed.
# If any port is already in use, the occupying process is killed first.

$ErrorActionPreference = 'Stop'

function Stop-Port {
    param([int]$Port)
    $conns = netstat -ano 2>$null | Select-String ":$Port\s" | Where-Object { $_ -match 'LISTENING' }
    foreach ($line in $conns) {
        if ($line -match '\s+(\d+)\s*$') {
            $procId = [int]$matches[1]
            try {
                Stop-Process -Id $procId -Force -ErrorAction Stop
                Write-Host "  Killed PID $procId occupying port $Port"
            } catch {}
        }
    }
}

Write-Host "Checking ports..."
Stop-Port 9001
Stop-Port 8000
Stop-Port 4200
Start-Sleep -Milliseconds 500

# Activate the virtual environment if not already active
if (-not $env:VIRTUAL_ENV) {
    $venvPath = Join-Path $PSScriptRoot ".venv\Scripts\Activate.ps1"
    if (Test-Path $venvPath) {
        Write-Host "Activating virtual environment..."
        . $venvPath
    } else {
        Write-Host "Virtual environment not found. Please create one in .venv."
        exit 1
    }
}

# Start Mock API on port 9001
Write-Host "Starting Mock API on port 9001..."
$mockapi = Start-Process -NoNewWindow -PassThru -FilePath python `
    -ArgumentList "-m", "uvicorn", "mock_api.server:app", "--port", "9001"

# Start FastAPI backend on port 8000
Write-Host "Starting FastAPI backend on port 8000..."
$backend = Start-Process -NoNewWindow -PassThru -FilePath python `
    -ArgumentList "-m", "uvicorn", "backend.main:app", "--port", "8000"

# Wait for the backend to accept TCP connections before starting the frontend.
# A raw socket probe to 127.0.0.1 is used instead of Invoke-RestMethod so the check
# does not depend on the WinINET/HTTP/proxy stack (which can stall localhost probes).
Write-Host "Waiting for backend to be ready..." -NoNewline
$maxWait = 90
$waited  = 0
$ready   = $false
while ($waited -lt $maxWait) {
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $tcp.Connect("127.0.0.1", 8000)
        if ($tcp.Connected) {
            $ready = $true
            Write-Host " ready!"
            break
        }
    } catch {
        Write-Host "." -NoNewline
        Start-Sleep -Seconds 2
        $waited += 2
    } finally {
        $tcp.Dispose()
    }
}
if (-not $ready) {
    Write-Host " timed out after $maxWait seconds."
    Write-Host "Backend did not start in time - check the console for errors."
    Stop-Process -Id $mockapi.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    exit 1
}

# Start Angular frontend on port 4200
# Disable the Angular CLI analytics consent prompt so the dev server never blocks on input.
$env:NG_CLI_ANALYTICS = "false"
Write-Host "Starting Angular frontend on port 4200..."
$uiPath = Join-Path $PSScriptRoot "frontend"
$frontend = Start-Process -NoNewWindow -PassThru -FilePath cmd `
    -ArgumentList "/c", "npm", "start" -WorkingDirectory $uiPath

Write-Host ""
Write-Host "All servers started."
Write-Host "  Mock API: http://localhost:9001"
Write-Host "  Backend : http://localhost:8000"
Write-Host "  Swagger : http://localhost:8000/docs"
Write-Host "  Frontend: http://localhost:4200"
Write-Host ""
Write-Host "Press Enter to stop all servers..."
[void][System.Console]::ReadLine()

Write-Host "Stopping servers..."
Stop-Process -Id $mockapi.Id  -Force
Stop-Process -Id $backend.Id  -Force
Stop-Process -Id $frontend.Id -Force
Write-Host "Done."
