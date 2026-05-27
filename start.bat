@echo off
title SmartBar

echo Cleaning pycache...
if exist "backend\src\smartbar\__pycache__" rd /s /q "backend\src\smartbar\__pycache__"
if exist "backend\src\smartbar\api\__pycache__" rd /s /q "backend\src\smartbar\api\__pycache__"

echo Starting backend on port 8601...
start "Backend-8601" cmd /k "cd /d %~dp0backend && .venv\Scripts\python.exe -m uvicorn smartbar.api:app --port 8601 --reload"

timeout /t 3 /nobreak >/dev/null

echo Starting frontend on port 8600...
start "Frontend-8600" cmd /k "cd /d %~dp0web && npm run dev -- -p 8600"

echo.
echo Frontend: http://localhost:8600
echo Backend:  http://localhost:8601
echo.
pause
