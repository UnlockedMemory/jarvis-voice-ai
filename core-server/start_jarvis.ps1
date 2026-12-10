param(
    [string]$Pin = "1234",
    [int]$Port = 8787,
    [switch]$NoDesktopWindow
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv .venv
    .\.venv\Scripts\pip.exe install -r requirements.txt
}

$env:JARVIS_PIN = $Pin
$env:JARVIS_PORT = "$Port"

if (-not $NoDesktopWindow) {
    $url = "http://127.0.0.1:$Port"
    Start-Job -ScriptBlock {
        param($targetUrl)
        Start-Sleep -Seconds 2
        $edge = Get-Command msedge -ErrorAction SilentlyContinue
        if ($edge) {
            Start-Process msedge "--app=$targetUrl"
        } else {
            Start-Process $targetUrl
        }
    } -ArgumentList $url | Out-Null
}

Write-Host "Starting Jarvis Voice AI Server on port $Port (PIN: $Pin)..."
.\.venv\Scripts\python.exe server.py
