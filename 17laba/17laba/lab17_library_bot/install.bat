@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 -m venv .venv
if errorlevel 1 goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Установка завершена. Откройте файл .env, добавьте BOT_TOKEN и запустите run.bat.
pause
exit /b 0
:error
echo Не удалось создать виртуальное окружение. Установите Python 3.11 или новее.
pause
exit /b 1
