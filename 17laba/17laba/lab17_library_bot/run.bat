@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
    echo Сначала запустите install.bat
    pause
    exit /b 1
)
if not exist .env (
    echo Не найден .env. Скопируйте .env.example в .env и укажите BOT_TOKEN.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
python bot.py
pause
