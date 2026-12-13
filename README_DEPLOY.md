# تشغيل البوت 24 ساعة

## الطريقة 0 — Railway (أسهل خادم، بدون أوامر أو SSH)
1. أنشئ حساباً في **GitHub** (إن لم يكن لديك)، ثم افتح **railway.app** وسجّل الدخول بـ GitHub.
2. أنشئ مستودعاً جديداً في GitHub وارفع مجلد المشروع كاملاً فيه (بالسحب والإفلات من المتصفح يكفي — لا تحتاج Git).
3. في Railway: **New Project → Deploy from GitHub repo** واختر المستودع. سيعمل البوت تلقائياً (`railway.json` و`Procfile` جاهزان).
4. افتح تبويب **Variables** وأضف نفس قيم ملف `.env` (التوكن، `BOT_USERNAME=alrifaiiqbot`، `MANAGER_USERNAME=nothing4141`، `SCHOOL_NAME`، `DATABASE_URL`). لا ترفع `.env` نفسه.
5. أرسل `/start` للبوت من @nothing4141.

التكلفة: رصيد مجاني 5$ شهرياً يكفي عادةً لبوت مدرسة صغير يعمل طوال الشهر؛ بعده يُحتاج رصيد/بطاقة. ليس مجانياً 100% مثل Oracle، لكنه الأسهل بلا أوامر.

## الطريقة 1 — على كمبيوترك (مجاني، لكن الكمبيوتر يجب أن يبقى شغّالاً)
1. افتح `deploy\start_local.bat` بالنقر المزدوج — سيعمل البوت ويعيد التشغيل تلقائياً إن توقف.
2. للتشغيل تلقائياً عند تسجيل الدخول:
   - اضغط `Win + R` → اكتب `shell:startup` → Enter.
   - ضع اختصاراً (Shortcut) لملف `start_local.bat` داخل المجلد الذي يفتح.
3. امنع النوم: من PowerShell كمسؤول:
   ```powershell
   powercfg /change standby-timeout-ac 0
   ```
⚠️ لاحظ أن الاتصال بـ `api.telegram.org` كان محجوباً من بيئة جهازك؛ إن بقي محجوباً فلن يعمل البوت محلياً — استخدم الطريقة 2.

## الطريقة 2 — سحابة مجانية دائمة (موصى بها)
Github وحده لا يصلح (Actions يتوقف بعد وقت وغير مخصص لبوت دائم). استخدم **Oracle Cloud Always Free** (مجاني فعلياً بشكل دائم، وخارجه لا يكون Telegram محجوباً):

1. أنشئ حساباً في Oracle Cloud Free Tier، ثم أنشئ VM ب-system Ubuntu 22.04/24.04 (المواصفات المجانية تكفي).
2. احصل على IP العام واسم المستخدم `ubuntu` + مفتاح SSH.
3. انسخ المشروع كاملاً (ومعه `.env`) من Windows:
   ```powershell
   scp -r D:\school-grades-bot ubuntu@IP_الخادم:~/school-grades-bot
   ```
4. ادخل الخادم وشغّل سكربت الإعداد:
   ```bash
   ssh ubuntu@IP_الخادم
   bash ~/school-grades-bot/deploy/setup_ubuntu.sh
   ```
5. السكربت ينشئ خدمة `systemd` تشغّل البوت تلقائياً وتعيده بعد أي توقف. تابع السجلات:
   ```bash
   sudo journalctl -u school-bot -f
   ```
6. أرسل `/start` للبوت من @nothing4141 — ستصبح مديراً تلقائياً.

أوامر مفيدة:
```bash
sudo systemctl restart school-bot   # بعد تعديل .env
sudo systemctl stop school-bot
sudo systemctl status school-bot
```

بدائل أخرى: Render / Railway / Fly.io (لها قيود على الخطة المجانية: نوم تلقائي أو رصيد محدود).

## ملاحظة أمنية
لا ترفع `.env` إلى GitHub أو أي مستودع عام — يحتوي على التوكن.
