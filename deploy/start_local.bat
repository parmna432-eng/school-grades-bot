@echo off
chcp 65001 >nul
cd /d D:\school-grades-bot
:loop
echo [%date% %time%] Starting bot...
python bot.py
echo [%date% %time%] Bot stopped, restarting in 10s...
timeout /t 10 >nul
goto loop
