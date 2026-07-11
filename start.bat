@echo off
title SmartBar

echo Cleaning pycache...
if exist "backend\src\smartbar\__pycache__" rd /s /q "backend\src\smartbar\__pycache__"
if exist "backend\src\smartbar\api\__pycache__" rd /s /q "backend\src\smartbar\api\__pycache__"

echo Starting ASR server (FunASR) on port 10095...
start "ASR-10095" cmd /k "cd /d %~dp0backend && .venv\Scripts\python.exe asr_server.py"

timeout /t 2 /nobreak >nul

echo Starting backend on port 8601...
start "Backend-8601" cmd /k "cd /d %~dp0backend && .venv\Scripts\python.exe -m uvicorn smartbar.api:app --port 8601 --reload"

timeout /t 3 /nobreak >nul

echo Starting frontend on port 8700...
start "Frontend-8700" cmd /k "cd /d %~dp0web && npm run dev -- -p 8700"

echo.
echo Frontend: http://localhost:8700
echo Backend:  http://localhost:8601
echo ASR:      http://localhost:10095
echo.
pause
