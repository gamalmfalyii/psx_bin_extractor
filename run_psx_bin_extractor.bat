@echo off
setlocal

cd /d "%~dp0"

if "%~1"=="" (
  echo Drag a PlayStation .bin file onto this launcher, or run:
  echo run_psx_bin_extractor.bat "C:\path\to\game.bin"
  pause
  exit /b 1
)

where py >nul 2>nul
if %errorlevel%==0 (
  py psx_bin_extractor.py %*
  pause
  exit /b %errorlevel%
)

where python >nul 2>nul
if %errorlevel%==0 (
  python psx_bin_extractor.py %*
  pause
  exit /b %errorlevel%
)

set "BUNDLED_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%BUNDLED_PYTHON%" (
  "%BUNDLED_PYTHON%" psx_bin_extractor.py %*
  pause
  exit /b %errorlevel%
)

echo Python was not found. Install Python from https://www.python.org/downloads/windows/ and try again.
pause
