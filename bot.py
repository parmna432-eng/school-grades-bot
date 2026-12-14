"""نقطة تشغيل بوت الدرجات المدرسي"""
from __future__ import annotations

import asyncio
import logging
import sys

from apscheduler.schedulers.background import BackgroundScheduler
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.request import HTTPXRequest
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes,
    MessageHandler, filters,
)

from config import BACKUP_INTERVAL_HOURS, BOT_TOKEN, PROXY_URL
from database import init_db
from handlers import admin as adm
from handlers import student as stu
from handlers.helpers import (
    S_ACTIVATE, S_APPEAL, S_ADD_STUDENTS, S_ADD_STUDENTS_MANUAL, S_ADD_SUPERVISOR,
    S_ADD_SUBJECT, S_BROADCAST, S_BROADCAST_SECTION, S_BROADCAST_SECTION_TEXT,
    S_DELETE_STUDENT, S_EDIT_STUDENT, S_REISSUE, S_UPLOAD_GRADES,
    S_UPLOAD_GRADES_MANUAL, bootstrap_manager, cached_role, cached_student,
    clear_user_cache, get_bound_student, role_of, store_username,
)
from keyboards import main_menu
from utils.backup import cleanup_old_backups, make_backup
from utils.keepalive import start_keepalive

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from logging.handlers import RotatingFileHandler

_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_file_handler = RotatingFileHandler(
    "bot.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8"
)
_file_handler.setFormatter(logging.Formatter(_LOG_FORMAT))
logging.basicConfig(
    format=_LOG_FORMAT,
    level=logging.INFO,
    handlers=[logging.StreamHandler(), _file_handler],
)
log = logging.getLogger("school-bot")

ADMIN_STATES = {
    S_ADD_STUDENTS, S_ADD_STUDENTS_MANUAL, S_ADD_SUPERVISOR, S_ADD_SUBJECT,
    S_BROADCAST, S_BROADCAST_SECTION, S_BROADCAST_SECTION_TEXT,
    S_DELETE_STUDENT, S_EDIT_STUDENT, S_REISSUE,
    S_UPLOAD_GRADES, S_UPLOAD_GRADES_MANUAL,
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    log.info("📩 START from %s (@%s)", uid, update.effective_user.username)
    clear_user_cache(context)
    store_username(uid, update.effective_user.username or "")
    bootstrapped = bootstrap_manager(uid, update.effective_user.username or "")
    role = role_of(uid)

    if context.args and context.args[0].startswith("code_"):
        code = context.args[0][5:]
        context.user_data["state"] = S_ACTIVATE
        await update.message.reply_text(
            "🔗 وصلني رابط التفعيل. اضغط الزر أدناه لتفعيل حسابك بهذا الكود:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ تفعيل الحساب", callback_data=f"act:use:{code}")
            ]]),
        )
        return

    context.user_data["state"] = None
    if role in ("manager", "supervisor"):
        greeting = "👋 أهلاً بك في لوحة إدارة بوت الدرجات."
        if bootstrapped:
            greeting += "\n\n✅ تم تعيينك *المدير الرئيسي* تلقائياً (أول دخول). يمكنك الآن إضافة المشرفين من لوحة الإدارة."
        await update.message.reply_text(
            greeting,
            reply_markup=main_menu(True, role == "manager", False),
        )
        return
    if role == "student":
        student = get_bound_student(uid)
        if student:
            await stu.show_home(update, context, student)
            return
    await update.message.reply_text(
        "🎓 مرحباً بك في بوت الدرجات.\n"
        "فعّل حسابك مرة واحدة بالكود السري أو رمز QR الذي تسلّمته من المدرسة.",
        reply_markup=main_menu(False, False, False),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    role = role_of(update.effective_user.id)
    await update.message.reply_text(
        "ℹ️ الأوامر:\n/start — القائمة الرئيسية\n/help — المساعدة\n\n"
        "للاستعلام عن الدرجات: فعّل حسابك ثم اضغط «درجاتي».",
        reply_markup=main_menu(
            role in ("manager", "supervisor"), role == "manager", role == "student"
        ),
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    data = update.callback_query.data or ""
    uid = update.effective_user.id
    log.info("📩 CLICK %s from %s", data, uid)
    student = cached_student(context, uid)

    if await stu.handle_callback(update, context, data, student):
        return
    if await adm.handle_callback(update, context, data):
        return
    await update.callback_query.answer()


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    state = context.user_data.get("state")
    uid = update.effective_user.id
    log.info("📩 MESSAGE from %s state=%s", uid, state)
    student = cached_student(context, uid)

    if state == S_ACTIVATE:
        await stu.activate_with_code(update, context, update.message.text or "")
        return
    if state == S_APPEAL:
        if student:
            await stu.save_appeal(update, context, student)
        else:
            context.user_data["state"] = None
            await update.message.reply_text("⚠️ فعّل حسابك أولاً.")
        return
    if state in ADMIN_STATES:
        if await adm.handle_message(update, context, state):
            return

    role = role_of(uid)
    await update.message.reply_text(
        "استخدم الأزرار للتنقل أو أرسل /start للعودة للقائمة الرئيسية.",
        reply_markup=main_menu(
            role in ("manager", "supervisor"), role == "manager", role == "student"
        ),
    )


def _scheduled_backup() -> None:
    try:
        make_backup()
        cleanup_old_backups()
        log.info("نسخة احتياطية تلقائية اكتملت")
    except Exception:
        log.exception("فشل النسخ الاحتياطي التلقائي")


async def post_init(application: Application) -> None:
    try:
        me = await application.bot.get_me()
        log.info("✅ BOT USERNAME: @%s | NAME: %s", me.username, me.first_name)
    except Exception as exc:
        log.error("❌ تعذّر الاتصال بـ Telegram: %s", exc)

    def start_scheduler():
        scheduler = BackgroundScheduler(timezone="UTC")
        scheduler.add_job(
            _scheduled_backup, "interval", hours=BACKUP_INTERVAL_HOURS, id="daily_backup"
        )
        scheduler.start()

    await asyncio.to_thread(start_scheduler)
    log.info("تم تشغيل جدولة النسخ الاحتياطي كل %s ساعة", BACKUP_INTERVAL_HOURS)


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("⚠️ لم يتم ضبط BOT_TOKEN — انسخ .env.example إلى .env واملأ التوكن.")
    init_db()
    start_keepalive()
    builder = Application.builder().token(BOT_TOKEN)
    if PROXY_URL:
        log.info("استخدام بروكسي: %s", PROXY_URL)
        builder = builder.request(HTTPXRequest(proxy=PROXY_URL))
    application = builder.post_init(post_init).build()
    async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        log.exception("خطأ أثناء معالجة تحديث", exc_info=context.error)

    application.add_error_handler(on_error)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(on_callback))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, on_message)
    )
    application.add_handler(
        MessageHandler(filters.PHOTO | filters.Document.ALL, on_message)
    )
    log.info("البوت يعمل الآن ...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
