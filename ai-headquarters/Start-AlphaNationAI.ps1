#requires -Version 5.1
$ErrorActionPreference = "Stop"

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$bridgePath = Join-Path $scriptRoot "local_bridge.py"
if (-not (Test-Path -LiteralPath $bridgePath)) {
    throw "local_bridge.py is missing beside this script."
}

$pythonCandidates = @()
$pyCommand = Get-Command py.exe -ErrorAction SilentlyContinue
if ($pyCommand) { $pythonCandidates += $pyCommand.Source }
$pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
if ($pythonCommand -and $pythonCommand.Source -notlike "*WindowsApps*") {
    $pythonCandidates += $pythonCommand.Source
}
$pythonCandidates += @(
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
    "C:\Program Files\Python312\python.exe",
    "C:\Program Files\Python313\python.exe"
)

$python = $pythonCandidates |
    Where-Object { $_ -and (Test-Path -LiteralPath $_) } |
    Select-Object -First 1
if (-not $python) {
    throw "Python 3.10+ was not found. Install it from https://www.python.org/downloads/windows/ and run this script again."
}
$pythonVersion = & $python --version 2>&1
if ($LASTEXITCODE -ne 0) { throw "Python could not start: $pythonVersion" }
Write-Host "Python: $pythonVersion" -ForegroundColor Green

$ollamaExe = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
$ollamaCommand = Get-Command ollama.exe -ErrorAction SilentlyContinue
if ($ollamaCommand) { $ollamaExe = $ollamaCommand.Source }
if (-not (Test-Path -LiteralPath $ollamaExe)) {
    throw "Ollama was not found. Install Ollama and pull qwen2.5:3b."
}

try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 8
} catch {
    throw "Ollama is not responding at 127.0.0.1:11434. Start Ollama and retry."
}
$modelName = "qwen2.5:3b"
$installedModels = @($health.models | ForEach-Object { $_.name })
if ($installedModels -notcontains $modelName) {
    throw "Model qwen2.5:3b is missing. Run ollama pull qwen2.5:3b."
}

$stateDirectory = Join-Path $env:LOCALAPPDATA "AlphaNationAI"
New-Item -ItemType Directory -Force -Path $stateDirectory | Out-Null
$tokenPath = Join-Path $stateDirectory "bridge-token.txt"
if (-not (Test-Path -LiteralPath $tokenPath)) {
    $token = (& $python -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
    if ($LASTEXITCODE -ne 0 -or $token.Length -lt 40) {
        throw "A secure local bridge token could not be generated."
    }
    Set-Content -LiteralPath $tokenPath -Value $token -NoNewline -Encoding ASCII
} else {
    $token = (Get-Content -LiteralPath $tokenPath -Raw).Trim()
}
if ($token.Length -lt 32) { throw "The saved local token is invalid. Delete the token file and retry." }
$userSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if ([string]::IsNullOrWhiteSpace($userSid)) { throw "Could not identify the current Windows user." }
& icacls.exe $tokenPath /inheritance:r /grant:r ("*" + $userSid + ":(R,W)") "*S-1-5-18:(F)" | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Could not restrict access to the private token file."
}

Write-Host ""
Write-Host "Alpha Nation local AI bridge is ready to start." -ForegroundColor Green
Write-Host "A private token file is open in Notepad. Copy its contents into the Local AI access-token field in the private AI HQ dashboard." -ForegroundColor Cyan
Write-Host "Token file: $tokenPath" -ForegroundColor Yellow
Write-Host "Dashboard: https://alpha-nation-ai-hq.aalphanation.workers.dev" -ForegroundColor Cyan
Write-Host "If Chrome asks whether the dashboard may access local network devices, allow it for this site."
Write-Host "Keep this PowerShell window open. Press Ctrl+C here to stop the bridge."
Start-Process -FilePath "notepad.exe" -ArgumentList $tokenPath
Write-Host ""
$env:ALPHA_HQ_BRIDGE_TOKEN = $token
try {
    & $python -u $bridgePath
} finally {
    Remove-Item Env:ALPHA_HQ_BRIDGE_TOKEN -ErrorAction SilentlyContinue
}
