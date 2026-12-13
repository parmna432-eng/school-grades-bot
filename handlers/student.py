"""واجهة الطالب: التفعيل لمرة واحدة + عرض الدرجات"""
from __future__ import annotations

from datetime import datetime, timezone

from telegram import Update
from telegram.ext import ContextTypes

from config import BLOCK_MINUTES, MAX_ATTEMPTS, WELCOME_MESSAGE
from database import Admin, Appeal, Grade, Student, Subject, ViewLog, get_session
from keyboards import activation_kb, subject_card_kb, subjects_kb, student_home_kb
from utils.grades import build_card, compute, normalize_digits
from utils.security import verify_code
from .helpers import S_ACTIVATE, S_APPEAL, reply

GENDER_SUFFIX = ""


def welcome_text(student: Student) -> str:
    section = f" — الشعبة: {student.section}" if student.section else ""
    return (
        f"{WELCOME_MESSAGE}\n\n"
        f"🎓 الاسم: {student.full_name}\n"
        f"📚 الصف: السادس العلمي{section}\n"
        f"🔢 رقم الطالب: {student.student_no}\n\n"
        "اختر ما تريد من الأزرار أدناه:"
    )


async def show_home(update: Update, context: ContextTypes.DEFAULT_TYPE, student: Student) -> None:
    text = welcome_text(student)
    kb = student_home_kb()
    if update.callback_query:
        await reply(update.callback_query, text, kb)
    else:
        await update.message.reply_text(text, reply_markup=kb)
    context.user_data["state"] = None


async def grades_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, student: Student) -> None:
    with get_session() as s:
        subjects = (
            s.query(Subject)
            .join(Grade, Grade.subject_id == Subject.id)
            .filter(
                Grade.student_id == student.id,
                Grade.published.is_(True),
                Subject.active.is_(True),
            )
            .order_by(Subject.sort_order, Subject.id)
            .all()
        )
    query = update.callback_query
    if not subjects:
        await reply(query, "📭 لا توجد درجات منشورة حتى الآن.", student_home_kb())
        return
    await reply(
        query,
        "اختر المادة للاطلاع على درجاتك:",
        subjects_kb(subjects),
    )


async def show_subject(
    update: Update, context: ContextTypes.DEFAULT_TYPE, student: Student, subject_id: int
) -> None:
    with get_session() as s:
        grade = s.query(Grade).filter(
            Grade.student_id == student.id, Grade.subject_id == subject_id
        ).first()
        subject = s.query(Subject).filter(Subject.id == subject_id).first()
        if not grade or not grade.published or not subject:
            await reply(update.callback_query, "🚫 هذه الدرجة غير متاحة حالياً.", student_home_kb())
            return
        values = {
            key: getattr(grade, key)
            for key in (
                "month1", "month2", "term1", "midterm", "month3", "month4",
                "term2", "annual", "final_exam", "final",
            )
        }
        s.add(ViewLog(student_id=student.id, subject_id=subject_id))
        s.commit()
    text = build_card(subject.name, compute(values))
    await reply(update.callback_query, text, subject_card_kb(subject_id), parse_mode="Markdown")


async def activate_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await reply(
        query,
        "🔐 أدخل الكود السري الذي تسلّمته من المدرسة (أو امسح رمز QR ثم أرسل الكود):",
        None,
    )
    context.user_data["state"] = S_ACTIVATE


async def activate_with_code(
    update: Update, context: ContextTypes.DEFAULT_TYPE, raw_code: str
) -> None:
    code = normalize_digits(raw_code).strip().upper().replace(" ", "")
    uid = update.effective_user.id

    # حماية من التخمين المتكرر
    blocked_until = context.user_data.get("bu")
    if blocked_until and blocked_until > datetime.now(timezone.utc):
        remaining = int((blocked_until - datetime.now(timezone.utc)).total_seconds() // 60) + 1
        await update.effective_message.reply_text(
            f"⛔ محاولات كثيرة خاطئة. حاول بعد {remaining} دقيقة."
        )
        return

    if not code:
        await update.effective_message.reply_text("⚠️ لم أستلم كوداً صحيحاً.")
        return

    with get_session() as s:
        already = s.query(Student).filter(Student.telegram_id == uid).first()
        if already:
            await update.effective_message.reply_text(
                "✅ حسابك مفعّل بالفعل. استخدم زر «درجاتي».", reply_markup=student_home_kb()
            )
            context.user_data["state"] = None
            return

        candidates = s.query(Student).filter(
            Student.code_hint == code[:3],
            Student.code_used.is_(False),
            Student.active.is_(True),
        ).all()
        found = next((st for st in candidates if verify_code(code, st.code_hash)), None)

        if found is None:
            attempts = context.user_data.get("fa", 0) + 1
            context.user_data["fa"] = attempts
            if attempts >= MAX_ATTEMPTS:
                from datetime import timedelta
                context.user_data["bu"] = datetime.now(timezone.utc) + timedelta(minutes=BLOCK_MINUTES)
                context.user_data["fa"] = 0
                await update.effective_message.reply_text(
                    f"⛔ تجاوزت عدد المحاولات المسموحة ({MAX_ATTEMPTS}). "
                    f"سيُقفل التفعيل مؤقتاً لـ {BLOCK_MINUTES} دقيقة."
                )
            else:
                await update.effective_message.reply_text(
                    f"❌ الكود غير صحيح. تبقى لك {MAX_ATTEMPTS - attempts} محاولة."
                )
            return

        if found.telegram_id and found.telegram_id != uid:
            await update.effective_message.reply_text(
                "🚫 هذا الكود مرتبط بحساب آخر. راجع الإدارة."
            )
            return

        found.telegram_id = uid
        found.code_used = True
        found.activated_at = datetime.now(timezone.utc)
        found.failed_attempts = 0
        found.blocked_until = None
        s.commit()
        student = Student(
            id=found.id, full_name=found.full_name, section=found.section,
            student_no=found.student_no, telegram_id=found.telegram_id,
        )

    context.user_data["state"] = None
    context.user_data["fa"] = 0
    await update.effective_message.reply_text(
        "✅ تم تفعيل حسابك نهائياً وربطه بحساب تليگرام هذا.\n" + welcome_text(student),
        reply_markup=student_home_kb(),
    )


async def start_appeal(
    update: Update, context: ContextTypes.DEFAULT_TYPE, subject_id: int
) -> None:
    query = update.callback_query
    context.user_data["appeal_subject"] = subject_id
    context.user_data["state"] = S_APPEAL
    await reply(
        query,
        "✉️ اكتب استفسارك أو اعتراضك على الدرجة وسيرسل مباشرة للإدارة:",
        None,
    )


async def save_appeal(
    update: Update, context: ContextTypes.DEFAULT_TYPE, student: Student
) -> None:
    from .helpers import notify

    text = (update.message.text or "").strip()
    if not text:
        return
    subject_id = context.user_data.get("appeal_subject", 0)
    with get_session() as s:
        s.add(Appeal(
            student_id=student.id,
            subject_id=subject_id or None,
            text=text[:2000],
        ))
        s.commit()
    context.user_data["state"] = None
    context.user_data.pop("appeal_subject", None)

    with get_session() as s:
        admins = s.query(Admin).all()
    recipients = [a.telegram_id for a in admins]
    if recipients:
        await notify(
            recipients,
            f"📨 استفسار جديد من الطالب {student.full_name} "
            f"(رقم {student.student_no}):\n{text[:800]}",
            context,
        )
    await update.message.reply_text(
        "✅ أُرسل استفسارك للإدارة. شكراً لتعاونك.", reply_markup=student_home_kb()
    )


async def handle_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE, data: str, student: Student | None
) -> bool:
    """يعيد True إذا تم التعامل مع الضغطة"""
    query = update.callback_query
    if data == "home":
        if student:
            await show_home(update, context, student)
        else:
            from keyboards import main_menu
            from .helpers import role_of
            role = role_of(query.from_user.id)
            await reply(
                query, "القائمة الرئيسية:",
                main_menu(role in ("manager", "supervisor"), role == "manager", role == "student"),
            )
        return True
    if data == "help":
        await reply(
            query,
            "ℹ️ طريقة الاستخدام:\n"
            "1️⃣ فعّل حسابك مرة واحدة بالكود السري أو رمز QR.\n"
            "2️⃣ اضغط «درجاتي» ثم اختر المادة.\n"
            "3️⃣ يمكنك إرسال استفسار عن أي درجة عبر زر الاعتراض.",
            None,
        )
        return True
    if data == "act:start":
        await activate_start(update, context)
        return True
    if data.startswith("act:use:"):
        await activate_with_code(update, context, data.split(":", 2)[2])
        return True
    if data == "stu:grades":
        if student:
            await grades_menu(update, context, student)
        else:
            await reply(query, "⚠️ فعّل حسابك أولاً.", activation_kb())
        return True
    if data.startswith("gsub:") and student:
        await show_subject(update, context, student, int(data.split(":", 1)[1]))
        return True
    if data.startswith("ap:") and student:
        subject_id = data.split(":", 1)[1]
        await start_appeal(
            update, context, 0 if subject_id == "general" else int(subject_id)
        )
        return True
    return False
