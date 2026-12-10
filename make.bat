@echo off
setlocal
REM Windows fallback when GNU Make is not installed. Usage: make.bat dev|test|demo

if "%~1"=="" goto usage
if /I "%~1"=="dev" goto dev
if /I "%~1"=="test" goto test
if /I "%~1"=="demo" goto demo
goto usage

:dev
echo Starting ATLAS backend (:8000) and frontend (:5173)
start "ATLAS backend" cmd /c "cd /d %~dp0backend && ..\.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
start "ATLAS frontend" cmd /c "cd /d %~dp0frontend && npm run dev"
echo Backend and frontend started in separate windows.
exit /b 0

:test
cd /d %~dp0backend
..\.venv\Scripts\python -m pytest -q
exit /b %ERRORLEVEL%

:demo
cd /d %~dp0backend
..\.venv\Scripts\python -m app.services.export import ../fixtures/demo_dataset.json
exit /b %ERRORLEVEL%

:usage
echo Usage: make.bat [dev^|test^|demo]
exit /b 1
