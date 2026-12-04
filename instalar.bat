@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if not exist config.ini copy config.example.ini config.ini
echo.
echo Edita config.ini con la clave de PostgreSQL.
notepad config.ini
pause
