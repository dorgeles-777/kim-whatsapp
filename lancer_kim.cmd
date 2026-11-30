@echo off
REM Demarre le backend Django et l'ecran admin React en local.
REM Usage : lancer_kim.cmd

set ROOT=%~dp0
set BACKEND=%ROOT%backend
set ADMINWEB=%ROOT%admin-web

echo ==============================================
echo   KIM - demarrage local
echo ==============================================
echo.

REM --- Base de donnees ---
"%BACKEND%\.venv\Scripts\python.exe" -c "import django" 2>nul
if errorlevel 1 (
  echo [ERREUR] Environnement Python absent.
  echo Lancez : cd backend ^&^& python -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
  pause
  exit /b 1
)

"%BACKEND%\.venv\Scripts\python.exe" -c "import django, os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','kim_backend.settings'); django.setup(); from django.db import connection; connection.cursor()" 2>nul
if errorlevel 1 (
  echo [INFO] Premiere execution : application des migrations...
  cd /d "%BACKEND%"
  "%BACKEND%\.venv\Scripts\python.exe" manage.py migrate
  "%BACKEND%\.venv\Scripts\python.exe" manage.py seed_data
)

if not exist "%BACKEND%\.env" (
  echo [INFO] Creation de backend\.env a partir de .env.example
  copy "%BACKEND%\.env.example" "%BACKEND%\.env" >nul
)

echo.
echo [1/2] Backend Django sur http://127.0.0.1:8000
start "KIM Backend" cmd /k "cd /d ""%BACKEND%"" && .venv\Scripts\python.exe manage.py runserver 8000"

echo [2/2] Ecran admin sur http://127.0.0.1:5173
start "KIM Admin" cmd /k "cd /d ""%ADMINWEB%"" && npm run dev"

echo.
echo ==============================================
echo   C'est pret.
echo   Ecran admin : http://127.0.0.1:5173
echo   API backend : http://127.0.0.1:8000/api/health
echo   Documentation: http://127.0.0.1:8000/admin
echo ==============================================
echo.
pause
