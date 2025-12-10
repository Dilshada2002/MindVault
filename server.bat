@echo off
REM server.bat — Start backend (Flask) and frontend (React) in separate PowerShell windows
REM Usage: double-click this file or run from PowerShell: .\server.bat

chcp 65001 >nul
set ROOT=%~dp0
set BACKEND=%ROOT%backend
set FRONTEND=%ROOT%frontend

echo Starting backend in a new PowerShell window...
start "Backend" powershell -NoExit -Command "Set-Location -LiteralPath '%BACKEND%'; echo Running Python: app.py; python -u app.py"

timeout /t 1 >nul

echo Starting frontend in a new PowerShell window...
start "Frontend" powershell -NoExit -Command "Set-Location -LiteralPath '%FRONTEND%'; echo Running: npm start; npm start"

echo All start commands dispatched. Two windows were opened: Backend and Frontend.
echo If dependencies are missing, first install backend requirements and frontend packages:
echo  - pip install -r "%BACKEND%requirements.txt"
echo  - npm install (inside the frontend folder)

pause