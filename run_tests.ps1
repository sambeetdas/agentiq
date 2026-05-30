# Run all Python tests in the tests/ folder using pytest
# Activates the virtual environment if not already active

$ErrorActionPreference = 'Stop'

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

Write-Host "Running all tests in the tests/ folder..."
pytest tests

if ($LASTEXITCODE -eq 0) {
    Write-Host "All tests passed."
} else {
    Write-Host "Some tests failed. See output above."
    exit $LASTEXITCODE
}
