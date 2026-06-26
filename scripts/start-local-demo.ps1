$ErrorActionPreference = "Stop"

$AppRoot = Split-Path -Parent $PSScriptRoot
$Port = 8008
$PidFile = Join-Path $AppRoot "mvt-credit-server.pid"
$OutLog = Join-Path $AppRoot "mvt-credit-server.out.log"
$ErrLog = Join-Path $AppRoot "mvt-credit-server.err.log"
$VenvPython = Join-Path $AppRoot ".venv\Scripts\python.exe"

function Test-PortListening {
    param([int]$Port)

    $connections = netstat -ano -p tcp | Select-String -Pattern "127\.0\.0\.1:$Port|0\.0\.0\.0:$Port"
    return [bool]$connections
}

Set-Location $AppRoot

if (Test-Path $PidFile) {
    $ExistingPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($ExistingPid) {
        $ExistingProcess = Get-Process -Id ([int]$ExistingPid) -ErrorAction SilentlyContinue
        if ($ExistingProcess -and (Test-PortListening -Port $Port)) {
            Write-Host "MVT Credit is already running on http://127.0.0.1:$Port/ (PID $ExistingPid)."
            exit 0
        }
    }
}

if (Test-PortListening -Port $Port) {
    Write-Host "Port $Port is already in use. Leaving the existing listener untouched."
    exit 0
}

if (Test-Path $VenvPython) {
    $Python = $VenvPython
} else {
    $Python = "python"
}

try {
    $Process = Start-Process -FilePath $Python -ArgumentList "serve.py" -WorkingDirectory $AppRoot -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog -WindowStyle Hidden -PassThru -ErrorAction Stop
    $StartedPid = $Process.Id
} catch {
    $LogCommand = "`"$Python`" serve.py >> `"$OutLog`" 2>> `"$ErrLog`""
    $CommandLine = "C:\Windows\System32\cmd.exe /d /c `"$LogCommand`""
    $Startup = ([wmiclass]"Win32_ProcessStartup").CreateInstance()
    $Startup.ShowWindow = 0
    $CreateResult = ([wmiclass]"Win32_Process").Create($CommandLine, $AppRoot, $Startup)

    if ($CreateResult.ReturnValue -ne 0) {
        throw "Failed to start MVT Credit. Win32_Process.Create returned $($CreateResult.ReturnValue)."
    }

    $StartedPid = $CreateResult.ProcessId
}

$StartedPid | Set-Content -Path $PidFile -Encoding ASCII

Write-Host "Started MVT Credit on http://127.0.0.1:$Port/ (PID $StartedPid)."
