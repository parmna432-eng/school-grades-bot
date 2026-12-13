#!/usr/bin/env bash
# تشغيل على Ubuntu 22.04/24.04 (مثلاً Oracle Cloud Always Free)
# استخدمه بعد رفع مجلد المشروع كاملاً مع ملف .env إلى /home/ubuntu/school-grades-bot
set -e

APP_DIR=/home/ubuntu/school-grades-bot

sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip

python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

sudo cp "$APP_DIR/deploy/school-bot.service" /etc/systemd/system/school-bot.service
sudo systemctl daemon-reload
sudo systemctl enable school-bot
sudo systemctl restart school-bot

echo "=== الحالة ==="
sudo systemctl status school-bot --no-pager
echo "=== السجلات ==="
sudo journalctl -u school-bot -f
