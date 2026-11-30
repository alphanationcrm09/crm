#requires -Version 5.1
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Data = Join-Path $Root "data"
$LogDir = Join-Path $Data "logs"
$Log = Join-Path $LogDir "startup.log"
$StateDir = Join-Path $env:LOCALAPPDATA "AlphaNationAI"
$TokenPath = Join-Path $StateDir "bridge-token.txt"
$Bridge = Join-Path $Root "local_bridge.py"
$Daemon = Join-Path $Root "automation_daemon.py"
New-Item -ItemType Directory -Force -Path $LogDir,$StateDir | Out-Null

function Write-Log([string]$Message) {
    $line = "$(Get-Date -Format o) $Message"
    Add-Content -LiteralPath $Log -Value $line -Encoding UTF8
}
function Find-Python {
    $candidates = @()
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) { $candidates += $py.Source }
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($python -and $python.Source -notlike "*WindowsApps*") { $candidates += $python.Source }
    $candidates += @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
        "C:\Program Files\Python312\python.exe",
        "C:\Program Files\Python313\python.exe"
    )
    return ($candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1)
}
function Test-Ollama {
    try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 4; return $true }
    catch { return $false }
}
function Test-Listener([int]$Port) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -eq "127.0.0.1" })
}

try {
    Write-Log "Startup supervisor beginning."
    $Python = Find-Python
    if (-not $Python) { throw "Python 3.10+ is not installed or not on PATH." }
    $version = & $Python --version 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Python failed to start: $version" }
    Write-Log "Python verified: $version"

    $OllamaExe = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    $OllamaCommand = Get-Command ollama.exe -ErrorAction SilentlyContinue
    if ($OllamaCommand) { $OllamaExe = $OllamaCommand.Source }
    if (-not (Test-Ollama)) {
        if (Test-Path -LiteralPath $OllamaExe) {
            Write-Log "Ollama API not responding; starting local Ollama service."
            Start-Process -FilePath $OllamaExe -ArgumentList "serve" -WindowStyle Hidden
            $ready = $false
            for ($i=0; $i -lt 30; $i++) { Start-Sleep -Seconds 4; if (Test-Ollama) { $ready = $true; break } }
            if (-not $ready) { Write-Log "Ollama did not become ready within 120 seconds. Other checks will continue." }
        } else {
            Write-Log "Ollama executable not found. Local AI tasks will remain unavailable until installed."
        }
    } else { Write-Log "Ollama API is already available." }

    if (-not (Test-Path -LiteralPath $TokenPath)) {
        $token = (& $Python -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
        if ($LASTEXITCODE -ne 0 -or $token.Length -lt 40) { throw "Could not generate the local bridge token." }
        Set-Content -LiteralPath $TokenPath -Value $token -NoNewline -Encoding ASCII
    } else { $token = (Get-Content -LiteralPath $TokenPath -Raw).Trim() }
    if ($token.Length -lt 32) { throw "Local bridge token file is invalid." }

    $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    & icacls.exe $TokenPath /inheritance:r /grant:r ("*" + $sid + ":(R,W)") "*S-1-5-18:(F)" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not restrict local token file permissions." }

    if (-not (Test-Listener 8765)) {
        $env:ALPHA_HQ_BRIDGE_TOKEN = $token
        $env:ALPHA_HQ_BRIDGE_PORT = "8765"
        Write-Log "Starting authenticated local bridge on loopback port 8765."
        Start-Process -FilePath $Python -ArgumentList @($Bridge) -WorkingDirectory $Root -WindowStyle Hidden
        Remove-Item Env:ALPHA_HQ_BRIDGE_TOKEN -ErrorAction SilentlyContinue
        Remove-Item Env:ALPHA_HQ_BRIDGE_PORT -ErrorAction SilentlyContinue
    } else { Write-Log "A listener already owns loopback port 8765; preserving it." }

    $daemonRunning = Get-CimInstance Win32_Process -Filter "name='python.exe' or name='pythonw.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*automation_daemon.py*" }
    if (-not $daemonRunning) {
        $PythonW = Join-Path (Split-Path -Parent $Python) "pythonw.exe"
        if (Test-Path -LiteralPath $PythonW) {
            Write-Log "Starting local automation scheduler without a visible console."
            Start-Process -FilePath $PythonW -ArgumentList @($Daemon, "--interval", "60") -WorkingDirectory $Root -WindowStyle Hidden
        } else {
            Write-Log "pythonw.exe unavailable; starting scheduler hidden with python.exe."
            Start-Process -FilePath $Python -ArgumentList @($Daemon, "--interval", "60") -WorkingDirectory $Root -WindowStyle Hidden
        }
    } else { Write-Log "Automation scheduler is already running." }
    Write-Log "Startup supervisor finished. Public publishing, CRM writes, customer messages and paid spend remain disabled."
} catch {
    Write-Log ("STARTUP ERROR: " + $_.Exception.Message)
    exit 1
}