param([switch]$Selenium)
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $env:LIBRARY_RUN_E2E = if ($Selenium) { "1" } else { "0" }
    & .\.venv\Scripts\python.exe -m pytest --html=reports/pytest.html --self-contained-html --junitxml=reports/pytest.xml
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
