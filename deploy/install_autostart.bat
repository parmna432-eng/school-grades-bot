@echo off
chcp 65001 >nul
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
copy /Y "D:\school-grades-bot\deploy\start_local.bat" "%STARTUP%\SchoolBot.bat" >nul
powercfg /change standby-timeout-ac 0 >nul 2>&1
echo.
echo تم التثبيت. البوت سيبدأ تلقائيا عند كل تسجيل دخول ل Windows.
echo لتشغيله الآن افتح الملف: D:\school-grades-bot\deploy\start_local.bat
echo.
pause
