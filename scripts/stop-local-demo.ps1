$ErrorActionPreference = "Stop"

$AppRoot = Split-Path -Parent $PSScriptRoot
$Port = 8008
$PidFile = Join-Path $AppRoot "mvt-credit-server.pid"

if (Test-Path $PidFile) {
    $ExistingPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($ExistingPid) {
        $ExistingProcess = Get-Process -Id ([int]$ExistingPid) -ErrorAction SilentlyContinue
        if ($ExistingProcess) {
            Stop-Process -Id ([int]$ExistingPid) -Force
            Write-Host "Stopped MVT Credit process $ExistingPid."
        }
    }
    Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
}

$listeners = netstat -ano -p tcp | Select-String -Pattern "127\.0\.0\.1:$Port|0\.0\.0\.0:$Port"
foreach ($listener in $listeners) {
    $parts = ($listener.Line -split "\s+") | Where-Object { $_ }
    $listenerPid = $parts[-1]
    if ($listenerPid -match "^\d+$") {
        Stop-Process -Id ([int]$listenerPid) -Force -ErrorAction SilentlyContinue
        Write-Host "Stopped listener on port $Port (PID $listenerPid)."
    }
}
