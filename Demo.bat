@echo off
setlocal DisableDelayedExpansion
title 4BYTE.exe - TaxiBJ
cd /d "%~dp0" || exit /b 1
set "DEMO_PY=.\.venv\Scripts\python.exe"
for %%F in ("%DEMO_PY%" "demo\run.py" "demo\trafficai-frontend\dist\index.html") do (
    if not exist "%%~F" (
        echo Eksik dosya: %%~F
        pause
        exit /b 1
    )
)
echo TaxiBJ baslatiliyor. Durdurmak icin bu pencerede Ctrl+C kullan.
powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$url = 'http://localhost:8000/forecast';" ^
  "$limit = (Get-Date).AddSeconds(90);" ^
  "$server = $null;" ^
  "do {" ^
  "  if ($server -and $server.HasExited) { throw 'Sunucu baslatilamadi.' }" ^
  "  try { $h = Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2 -UseBasicParsing }" ^
  "  catch { $h = $null }" ^
  "  if ($h) { break }" ^
  "  if (!$server) {" ^
  "    $server = Start-Process $env:DEMO_PY -ArgumentList '-B -X utf8 demo\run.py' -PassThru -NoNewWindow;" ^
  "  }" ^
  "  Start-Sleep -Milliseconds 400;" ^
  "} while ((Get-Date) -lt $limit);" ^
  "$m = $h.features.forecast.models;" ^
  "if (!$m.m1.ready -or !$m.m3.ready -or $m.m1.backend -ne 'real' -or $m.m3.backend -ne 'real') {" ^
  "  if ($server -and !$server.HasExited) { $server.Kill() }" ^
  "  throw 'M1 ve M3 hazir degil. Model dosyalarini ve 8000 portunu kontrol et.';" ^
  "}" ^
  "Write-Host $url;" ^
  "try {" ^
  "  Start-Process $url;" ^
  "  Write-Host 'Tahmin sayfasi tarayiciya gonderildi.';" ^
  "} finally { if ($server) { $server.WaitForExit() } }"
if errorlevel 1 (pause & exit /b 1)
