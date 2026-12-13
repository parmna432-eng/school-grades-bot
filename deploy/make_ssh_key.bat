@echo off
chcp 65001 >nul
set "KEY=%USERPROFILE%\.ssh\school_bot_key"
if not exist "%USERPROFILE%\.ssh" mkdir "%USERPROFILE%\.ssh"
if exist "%KEY%" (
  echo المفتاح موجود مسبقا. محتوى المفتاح العام:
) else (
  ssh-keygen -t ed25519 -f "%KEY%" -N "" >nul
  echo تم إنشاء المفتاح. انسخ هذا المحتوى وعند إنشاء السيرفر في Oracle الصقه في خانة SSH Key:
)
echo.
type "%KEY%.pub"
echo.
echo ═══ انسخ النص أعلاه كاملاً ═══
pause
