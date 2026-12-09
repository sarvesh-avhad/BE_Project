@echo off
setlocal
cd /d "%~dp0"
set "PATH=%ProgramFiles%\PostgreSQL\18\bin;%PATH%"
powershell.exe -NoProfile -File ".\scripts\local-db.ps1"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import httpx,sys; sys.exit(0 if httpx.get('http://127.0.0.1:8174/api/health',timeout=3,trust_env=False).is_success else 1)" 2>nul
if not errorlevel 1 (
  echo ClassMind is already running at http://127.0.0.1:8174
  exit /b 0
)
".venv\Scripts\python.exe" "scripts\serve.py"
if not errorlevel 1 exit /b 0
:failed
echo ClassMind startup failed. Check the error above.
pause
exit /b 1
