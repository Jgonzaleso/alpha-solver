@echo off
REM Doble clic para probar el demo localmente. Abre http://localhost:8777/
cd /d "%~dp0"
start "" http://localhost:8777/
python -m http.server 8777
