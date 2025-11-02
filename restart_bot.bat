@echo off
echo Stopping any running bot processes...
taskkill /IM python.exe /F >nul 2>&1
timeout /t 2 /nobreak >nul
echo Starting the bot...
python start_bot.py
pause