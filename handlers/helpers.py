"""دوال مشتركة بين المعالجات"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from telegram import InlineKeyboardMarkup, Update
from telegram.error import BadRequest, TelegramError
from telegram.ext import ContextTypes

from config import MANAGER_TELEGRAM_ID, MANAGER_USERNAME
from database import Admin, AuditLog, Student, get_session

# حالات انتظار الإدخال (تُخزّن في context.user_data['state'])
S_ACTIVATE = "activate"
S_ADD_STUDENTS = "add_students"
S_ADD_STUDENTS_MANUAL = "add_students_manual"
S_UPLOAD_GRADES = "upload_grades"
S_UPLOAD_GRADES_MANUAL = "upload_grades_manual"
S_REISSUE = "reissue"
S_EDIT_STUDENT = "edit_student"
S_DELETE_STUDENT = "delete_student"
S_BROADCAST = "broadcast"
S_BROADCAST_SECTION = "broadcast_section"
S_BROADCAST_SECTION_TEXT = "broadcast_section_text"
S_APPEAL = "appeal"
S_ADD_SUPERVISOR = "add_supervisor"
S_ADD_SUBJECT = "add_subject"


def get_admin(telegram_id: int) -> Admin | None:
    with get_session() as s:
        return s.query(Admin).filter(Admin.telegram_id == telegram_id).first()


def get_bound_student(telegram_id: int) -> Student | None:
    with get_session() as s:
        return s.query(Student).filter(
            Student.telegram_id == telegram_id, Student.active.is_(True)
        ).first()


def role_of(telegram_id: int) -> str | None:
    if telegram_id == MANAGER_TELEGRAM_ID and MANAGER_TELEGRAM_ID:
        return "manager"
    admin = get_admin(telegram_id)
    if admin:
        return admin.role
    if get_bound_student(telegram_id):
        return "student"
    return None


def is_admin(telegram_id: int) -> bool:
    return role_of(telegram_id) in ("manager", "supervisor")


def bootstrap_manager(telegram_id: int, username: str = "") -> bool:
    """يُعيّن المدير عبر يوزره عند أول دخول، ويحدّث معرّفه إن تغيّر حسابه."""
    if not MANAGER_USERNAME or (username or "").lstrip("@").lower() != MANAGER_USERNAME:
        return False
    with get_session() as s:
        manager = s.query(Admin).filter(Admin.role == "manager").first()
        if not manager:
            s.add(Admin(telegram_id=telegram_id, name="المدير الرئيسي", role="manager"))
            s.commit()
            return True
        if manager.telegram_id != telegram_id:
            manager.telegram_id = telegram_id
            s.commit()
            return True
    return False


def admin_name(telegram_id: int) -> str:
    admin = get_admin(telegram_id)
    return admin.name if admin else str(telegram_id)


def add_audit(telegram_id: int, action: str, details: str = "") -> None:
    with get_session() as s:
        s.add(AuditLog(
            admin_name=admin_name(telegram_id), action=action, details=details[:2000]
        ))
        s.commit()


async def reply(
    query,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    parse_mode: str | None = None,
) -> None:
    """تعديل رسالة أو إرسال جديدة إن تعذّر التعديل"""
    try:
        await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
    except BadRequest:
        await query.message.reply_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
    except TelegramError:
        pass


async def notify(telegram_ids: list[int], text: str, context: ContextTypes.DEFAULT_TYPE) -> None:
    async def send_one(chat_id: int):
        try:
            await context.bot.send_message(chat_id=chat_id, text=text)
        except TelegramError:
            pass

    await asyncio.gather(*(send_one(chat_id) for chat_id in telegram_ids))


def not_blocked(student: Student) -> bool:
    if student.blocked_until is None:
        return True
    return student.blocked_until <= datetime.now(timezone.utc)


def block_until(minutes: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)
