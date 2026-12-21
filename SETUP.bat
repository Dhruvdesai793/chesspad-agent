@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PY=.venv\Scripts\python.exe"
echo ChessPad - local setup and checks
echo Extract the whole ZIP first. This setup never asks for a team key.
if exist "%PY%" goto install
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
    python -m venv .venv
    if errorlevel 1 goto failed
    goto install
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto missing
py -3 -m venv .venv
if errorlevel 1 goto failed
:install
"%PY%" -c "import sys; sys.exit(sys.version_info < (3,10))" || goto missing
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
"%PY%" -m workshop doctor || goto failed
"%PY%" -m workshop test || goto failed
"%PY%" -m workshop compare start || goto failed
echo.
echo READY - open START_HERE.md and edit only my_agent.py.
echo Use .\.venv\Scripts\python.exe -m workshop doctor in PowerShell.
set "RC=0"
goto finish
:missing
echo Install Python 3.13 with pip and the launcher, then retry.
goto failed
:failed
echo SETUP FAILED - see START_HERE.md and the first error above.
set "RC=1"
:finish
popd
if /i not "%~1"=="--no-pause" pause
exit /b %RC%
