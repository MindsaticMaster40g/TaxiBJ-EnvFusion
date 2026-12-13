@echo off
setlocal DisableDelayedExpansion
title 4BYTE.exe - TaxiBJ
pushd "%~dp0" || exit /b 1
set "PY=.tools\.venv\Scripts\python.exe"
set "BASE=.tools\py313\tools\python.exe"
echo [1/4] Yerel Python ortami denetleniyor...
"%PY%" -I -B -m pip --version >nul 2>&1
if not errorlevel 1 goto packages
if exist "%BASE%" goto venv
echo Python 3.13.17 proje klasorune indiriliyor...
powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$ProgressPreference = 'SilentlyContinue';" ^
  "$hash = '0E667928BB4F19573C6CD88F65133B2E07B243A5C716F335B56AA66BB9EC6F82328256D22C3A29E23A0276AC5C6A6D786211FEAB524890AD1E56629196C6B29C';" ^
  "New-Item -ItemType Directory -Force -Path '.tools' | Out-Null;" ^
  "$file = '.tools\python313.zip';" ^
  "Invoke-WebRequest -UseBasicParsing 'https://api.nuget.org/v3-flatcontainer/python/3.13.17/python.3.13.17.nupkg' -OutFile $file;" ^
  "$sha = [Security.Cryptography.SHA512]::Create();" ^
  "$actual = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($file))).Replace('-','');" ^
  "if ($actual -ne $hash) { throw 'Python SHA512 uyusmuyor.' }" ^
  "Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
  "[IO.Compression.ZipFile]::ExtractToDirectory($file, '.tools\py313')"
if errorlevel 1 goto error
:venv
"%BASE%" -I -B -m venv .tools\.venv || goto error
:packages
"%PY%" -I -B -X utf8 demo\install.py || goto error
echo [4/4] M1 ve M3 yukleniyor. Durdurmak icin Ctrl+C kullan.
set "DEMO_CHECK="
if /i "%~1"=="--check" set "DEMO_CHECK=--check"
"%PY%" -I -B -X utf8 baslat.py "%DEMO_CHECK%" || goto error
popd
exit /b 0

:error
echo Acilis durdu. Interneti, klasor izinlerini ve 8000 portunu kontrol et.
if /i not "%~1"=="--check" pause
popd
exit /b 1
