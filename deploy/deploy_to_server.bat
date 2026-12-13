@echo off
chcp 65001 >nul
set "KEY=%USERPROFILE%\.ssh\school_bot_key"
set /p IP=اكتب IP السيرفر (مثال 129.159.xx.xx): 
if "%IP%"=="" goto :eof

echo جاري رفع الملفات...
scp -i "%KEY%" -r D:\school-grades-bot ubuntu@%IP%:~/school-grades-bot
if errorlevel 1 (
  echo فشل الرفع - تأكد من IP والمفتاح وإن السيرفر شغال.
  pause
  goto :eof
)

echo جاري التثبيت والتشغيل...
ssh -i "%KEY%" ubuntu@%IP% "bash ~/school-grades-bot/deploy/setup_ubuntu.sh"
echo.
echo خلاص. البوت يشتغل ويرجع لحاله بعد أي توقف.
echo أرسل /start للبوت من @nothing4141
pause
