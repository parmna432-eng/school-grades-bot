"""لوحة المدير والمشرفين"""
from __future__ import annotations

import asyncio
import io
from datetime import datetime, timezone

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from config import EXAM_LABELS, MAX_ATTEMPTS
from database import (
    Admin, Appeal, AuditLog, Grade, Student, Subject, get_session,
)
from keyboards import (
    admin_main_kb, back_admin_kb, broadcast_scope_kb, confirm_kb, exam_type_kb,
    publish_kb, students_menu_kb, subjects_pick_kb, upload_method_kb,
    add_students_method_kb,
)
from utils.backup import cleanup_old_backups, make_backup
from utils.exporters import generate_code_slips_pdf, generate_grade_list_pdf
from utils.grades import compute, normalize_digits
from utils.importers import (
    parse_grades_excel, parse_grades_image, parse_grades_text,
    parse_students_excel, parse_students_image, parse_students_text, ocr_image,
)
from utils.security import generate_code, hash_code
from .helpers import (
    S_ADD_STUDENTS, S_ADD_STUDENTS_MANUAL, S_ADD_SUPERVISOR, S_ADD_SUBJECT,
    S_BROADCAST, S_BROADCAST_SECTION, S_BROADCAST_SECTION_TEXT,
    S_DELETE_STUDENT, S_EDIT_STUDENT,
    S_REISSUE, S_UPLOAD_GRADES, S_UPLOAD_GRADES_MANUAL,
    add_audit, admin_name, notify, reply, role_of,
)


def require_admin(update: Update, manager: bool = False) -> str | None:
    uid = update.effective_user.id
    role = role_of(uid)
    if role not in ("manager", "supervisor"):
        return None
    if manager and role != "manager":
        return None
    return role


def _deny(update: Update, manager: bool = False) -> None:
    msg = "🚫 هذا الأمر مخصص للمدير فقط." if manager else "🚫 لا تملك صلاحية الإدارة."
    if update.callback_query:
        reply(update.callback_query, msg, None)
    else:
        update.message.reply_text(msg)


async def admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    role = require_admin(update)
    if not role:
        _deny(update)
        return
    context.user_data["state"] = None
    await reply(
        update.callback_query,
        "⚙️ لوحة الإدارة\nالصلاحية: " + ("مدير رئيسي" if role == "manager" else "مشرف"),
        admin_main_kb(role == "manager"),
    )


async def students_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not require_admin(update):
        _deny(update)
        return
    await reply(update.callback_query, "👥 إدارة الطلاب:", students_menu_kb())


async def _preview_students(items: list[dict]) -> str:
    lines = [f"تم استخراج {len(items)} طالباً. راجع قبل الحفظ:", ""]
    for i, item in enumerate(items[:25], 1):
        lines.append(f"{i}. رقم {item['student_no']} — {item['full_name']}" +
                     (f" — شعبة {item['section']}" if item.get("section") else ""))
    if len(items) > 25:
        lines.append(f"... و{len(items) - 25} طالباً آخر")
    return "\n".join(lines)


async def _preview_grades(items: list[dict], exam_key: str) -> str:
    label = EXAM_LABELS.get(exam_key, exam_key)
    lines = [f"تم استخراج {len(items)} درجة لـ «{label}». راجع قبل الاعتماد:", ""]
    for i, item in enumerate(items[:25], 1):
        lines.append(f"{i}. رقم {item['student_no']} — {item['value']}")
    if len(items) > 25:
        lines.append(f"... و{len(items) - 25} درجة أخرى")
    return "\n".join(lines)


async def _get_upload_bytes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bytes | None:
    message = update.message
    if message.document:
        file = await context.bot.get_file(message.document.file_id)
        buf = io.BytesIO()
        await file.download_to_memory(out=buf)
        return buf.getvalue()
    if message.photo:
        file = await context.bot.get_file(message.photo[-1].file_id)
        buf = io.BytesIO()
        await file.download_to_memory(out=buf)
        return buf.getvalue()
    await message.reply_text("⚠️ أرسل ملف Excel أو صورة واضحة.")
    return None


async def _save_students(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    items = context.user_data.get("draft_students", [])
    if not items:
        await update.callback_query.answer("لا توجد بيانات")
        return
    added, skipped, slips = 0, 0, []
    with get_session() as s:
        for item in items:
            exists = s.query(Student).filter(
                Student.student_no == item["student_no"],
                Student.section == item.get("section", ""),
                Student.full_name == item["full_name"],
            ).first()
            if exists:
                skipped += 1
                continue
            code = generate_code()
            s.add(Student(
                full_name=item["full_name"],
                section=item.get("section", "") or "",
                student_no=item["student_no"],
                code_hash=hash_code(code),
                code_hint=code[:3],
                active=True,
            ))
            slips.append({
                "full_name": item["full_name"], "section": item.get("section", ""),
                "student_no": item["student_no"], "code": code,
            })
            added += 1
        s.commit()
    add_audit(update.effective_user.id, "إضافة طلاب", f"أُضيف {added} طالباً، تخطي {skipped}")
    context.user_data["draft_students"] = None
    await reply(update.callback_query, f"✅ حُفظ {added} طالباً ({skipped} مكرر تم تخطيه).", back_admin_kb())
    if slips:
        try:
            pdf = await asyncio.to_thread(generate_code_slips_pdf, slips)
            await context.bot.send_document(
                chat_id=update.effective_user.id,
                document=pdf,
                filename="activation_slips.pdf",
                caption="✂️ قصاصات الأكواد — اطبعها ووزّعها على الطلاب. كل كود يُستخدم مرة واحدة.",
            )
        except Exception as exc:
            add_audit(update.effective_user.id, "فشل توليد قصاصات", str(exc))
            await context.bot.send_message(
                chat_id=update.effective_user.id,
                text=f"⚠️ حُفظ الطلاب لكن تعذّر توليد قصاصات PDF: {exc}",
            )


async def _save_grades(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    items = context.user_data.get("draft_grades", [])
    ctx = context.user_data.get("grade_ctx", {})
    subject_id, exam_key = ctx.get("subject_id"), ctx.get("exam_key")
    if not items or not subject_id or not exam_key:
        await update.callback_query.answer("لا توجد بيانات")
        return
    saved, missing = 0, []
    with get_session() as s:
        for item in items:
            student = s.query(Student).filter(
                Student.student_no == item["student_no"], Student.active.is_(True)
            ).first()
            if not student:
                missing.append(item["student_no"])
                continue
            grade = s.query(Grade).filter(
                Grade.student_id == student.id, Grade.subject_id == subject_id
            ).first()
            if not grade:
                grade = Grade(student_id=student.id, subject_id=subject_id)
                s.add(grade)
            setattr(grade, exam_key, str(item["value"]).strip())
            values = {key: getattr(grade, key) for key in (
                "month1", "month2", "term1", "midterm", "month3", "month4",
                "term2", "annual", "final_exam", "final",
            )}
            calc = compute(values)
            for key in ("term1", "term2", "annual", "final"):
                setattr(grade, key, calc[key])
            grade.published = False
            grade.updated_by = admin_name(update.effective_user.id)
            grade.updated_at = datetime.now(timezone.utc)
            saved += 1
        s.commit()
    add_audit(update.effective_user.id, "رفع درجات", f"{saved} درجة، نوع: {EXAM_LABELS.get(exam_key, exam_key)}")
    context.user_data["draft_grades"] = None
    text = f"✅ حُفظ {saved} درجة (لم تُنشر بعد)."
    if missing:
        text += "\n⚠️ أرقام غير موجودة: " + ", ".join(map(str, missing[:20]))
    await reply(update.callback_query, text, publish_kb(subject_id))


async def _publish(update: Update, context: ContextTypes.DEFAULT_TYPE, subject_id: int) -> None:
    if not require_admin(update):
        _deny(update)
        return
    with get_session() as s:
        subject = s.query(Subject).filter(Subject.id == subject_id).first()
        grades = s.query(Grade).filter(
            Grade.subject_id == subject_id, Grade.published.is_(False)
        ).all()
        for g in grades:
            g.published = True
        recipients = [
            g.student.telegram_id for g in grades
            if g.student.telegram_id and g.student.active
        ]
        s.commit()
        name = subject.name if subject else str(subject_id)
    add_audit(update.effective_user.id, "نشر درجات", f"مادة: {name} — {len(grades)} طالباً")
    await reply(update.callback_query, f"🚀 نُشرت درجات «{name}» لأعداد {len(grades)} طالباً.", admin_main_kb(role_of(update.effective_user.id) == "manager"))
    if recipients:
        await notify(recipients, f"📢 نُشرت درجات مادة «{name}». اضغط «درجاتي» للاطلاع.", context)


async def handle_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE, data: str
) -> bool:
    query = update.callback_query
    uid = update.effective_user.id

    if data == "adm:menu":
        await admin_menu(update, context)
        return True

    if data.startswith("adm:"):
        if not require_admin(update):
            _deny(update)
            return True
        action = data[4:]

        if action == "students":
            await students_menu(update, context)
        elif action == "add_students":
            await reply(query, "اختر طريقة إدخال قائمة الطلاب:", add_students_method_kb())
        elif action == "list_students":
            with get_session() as s:
                students = s.query(Student).filter(Student.active.is_(True)).order_by(Student.student_no).limit(100).all()
            text = "📋 الطلاب النشطون:\n" + "\n".join(
                f"• #{st.id} رقم {st.student_no} — {st.full_name}" +
                (f" ({st.section})" if st.section else "") for st in students
            ) if students else "لا يوجد طلاب بعد."
            await reply(query, text, back_admin_kb())
        elif action in ("reissue", "edit_student", "delete_student"):
            state = {"reissue": S_REISSUE, "edit_student": S_EDIT_STUDENT, "delete_student": S_DELETE_STUDENT}[action]
            context.user_data["state"] = state
            await reply(query, "أرسل رقم الطالب المطلوب:", None)
        elif action == "grades":
            with get_session() as s:
                subjects = s.query(Subject).filter(Subject.active.is_(True)).order_by(Subject.sort_order).all()
            await reply(query, "اختر المادة لرفع درجاتها:", subjects_pick_kb(subjects, "gsubpick"))
        elif action == "publish":
            with get_session() as s:
                subs = s.query(Subject).join(Grade).filter(
                    Grade.published.is_(False), Subject.active.is_(True)
                ).distinct().all()
            if not subs:
                await reply(query, "✅ لا توجد درجات بانتظار النشر.", back_admin_kb())
            else:
                rows = [[InlineKeyboardButton(s.name, callback_data=f"pub:{s.id}")] for s in subs]
                rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="adm:menu")])
                await reply(query, "اختر مادة لنشر درجاتها:", InlineKeyboardMarkup(rows))
        elif action == "lists":
            with get_session() as s:
                subjects = s.query(Subject).order_by(Subject.sort_order).all()
            await reply(query, "اختر المادة لتصدير قائمتها:", subjects_pick_kb(subjects, "alist"))
        elif action == "codes":
            await reply(
                query,
                "🔑 تُولَّد قصاصات الأكواد تلقائياً عند إضافة الطلاب.\n"
                "لأن الأكواد مخزّنة مشفّرة، لا يمكن إعادة طباعتها — استخدم «إصدار كود جديد لطالب» عند الفقدان.",
                back_admin_kb(),
            )
        elif action == "broadcast":
            await reply(query, "اختر نطاق التبليغ:", broadcast_scope_kb())
        elif action == "appeals":
            with get_session() as s:
                appeals = s.query(Appeal).filter(Appeal.resolved.is_(False)).order_by(Appeal.created_at).limit(30).all()
            if not appeals:
                await reply(query, "✅ لا توجد استفسارات مفتوحة.", back_admin_kb())
            else:
                rows = [[InlineKeyboardButton(
                    f"{a.student.full_name}: {a.text[:25]}", callback_data=f"resapp:{a.id}"
                )] for a in appeals]
                await reply(query, "✉️ الاستفسارات المفتوحة:", InlineKeyboardMarkup(rows))
        elif action == "subjects":
            with get_session() as s:
                subjects = s.query(Subject).order_by(Subject.sort_order).all()
            text = "📚 المواد الدراسية:\n" + "\n".join(
                f"• #{s.id} {s.name} {'(موقفة)' if not s.active else ''}" for s in subjects
            )
            rows = [[InlineKeyboardButton(s.name, callback_data=f"subjmenu:{s.id}")] for s in subjects]
            if role_of(uid) == "manager":
                rows.append([InlineKeyboardButton("➕ إضافة مادة", callback_data="subj:add")])
            await reply(query, text, InlineKeyboardMarkup(rows))
        elif action == "supervisors":
            if role_of(uid) != "manager":
                _deny(update, manager=True)
                return True
            with get_session() as s:
                admins = s.query(Admin).filter(Admin.role == "supervisor").all()
            text = "🛡️ المشرفون:\n" + ("\n".join(
                f"• {a.name} — {a.telegram_id} ( #{a.id})" for a in admins
            ) if admins else "لا يوجد مشرفون بعد.")
            rows = [[InlineKeyboardButton(f"إزالة {a.name}", callback_data=f"rmsup:{a.id}")] for a in admins]
            rows.append([InlineKeyboardButton("➕ إضافة مشرف", callback_data="sup:add")])
            await reply(query, text, InlineKeyboardMarkup(rows))
        elif action == "audit":
            with get_session() as s:
                logs = s.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(20).all()
            text = "📜 سجل الرقابة (آخر 20 عملية):\n" + "\n".join(
                f"• {l.created_at.strftime('%Y-%m-%d %H:%M')} — {l.admin_name}: {l.action} {l.details}"
                for l in logs
            ) if logs else "لا توجد عمليات مسجلة."
            await reply(query, text[:3500], back_admin_kb())
        elif action == "backup":
            if role_of(uid) != "manager":
                _deny(update, manager=True)
                return True
            try:
                path = await asyncio.to_thread(make_backup)
                await asyncio.to_thread(cleanup_old_backups)
                with open(path, "rb") as f:
                    await context.bot.send_document(
                        chat_id=uid, document=f, filename=path.name,
                        caption="💾 نسخة احتياطية لقاعدة البيانات",
                    )
                await reply(query, "✅ أُنشئت النسخة الاحتياطية وأُرسلت إليك.", back_admin_kb())
            except Exception as exc:
                await reply(query, f"❌ فشل النسخ الاحتياطي: {exc}", back_admin_kb())
        elif action == "archive":
            if role_of(uid) != "manager":
                _deny(update, manager=True)
                return True
            await reply(query, "⚠️ سيُؤرشف جميع الطلاب الحاليين ويُوقف حساباتهم. هل أنت متأكد؟", confirm_kb("archive:yes", "adm:menu"))

        return True

    if data.startswith("smethod:"):
        if not require_admin(update):
            _deny(update)
            return True
        method = data.split(":", 1)[1]
        if method == "manual":
            context.user_data["state"] = S_ADD_STUDENTS_MANUAL
            await reply(query, "أرسل الطلاب سطراً بسطر بصيغة:\n`15 | علي محمد حسن | أ`\n(الشعبة اختيارية)", None)
        else:
            context.user_data["state"] = S_ADD_STUDENTS
            context.user_data["add_method"] = method
            await reply(query, "📤 أرسل ملف Excel أو صورة A4 واضحة لقائمة الطلاب:", None)
        return True

    if data.startswith("gsubpick:"):
        if not require_admin(update):
            _deny(update)
            return True
        sid = int(data.split(":", 1)[1])
        context.user_data["grade_ctx"] = {"subject_id": sid}
        await reply(query, "اختر نوع الدرجة:", exam_type_kb(sid))
        return True

    if data.startswith("gexam:"):
        if not require_admin(update):
            _deny(update)
            return True
        _, sid, key = data.split(":")
        ctx = context.user_data.get("grade_ctx", {})
        ctx.update({"subject_id": int(sid), "exam_key": key})
        context.user_data["grade_ctx"] = ctx
        await reply(query, f"اختر طريقة رفع درجات «{EXAM_LABELS.get(key, key)}»:", upload_method_kb())
        return True

    if data.startswith("gmethod:"):
        if not require_admin(update):
            _deny(update)
            return True
        method = data.split(":", 1)[1]
        if method == "manual":
            context.user_data["state"] = S_UPLOAD_GRADES_MANUAL
            await reply(query, "أرسل الدرجات سطراً بسطر بصيغة:\n`15 | 85`\n(يمكن استخدام غ / م / معفى)", None)
        else:
            context.user_data["state"] = S_UPLOAD_GRADES
            context.user_data["grade_method"] = method
            await reply(query, "📤 أرسل ملف Excel أو صورة A4 واضحة للدرجات:", None)
        return True

    if data == "cfmstud":
        await _save_students(update, context)
        return True
    if data == "cfmgrade":
        await _save_grades(update, context)
        return True
    if data.startswith("pub:"):
        await _publish(update, context, int(data.split(":", 1)[1]))
        return True
    if data.startswith("pubnow:"):
        await _publish(update, context, int(data.split(":", 1)[1]))
        return True

    if data.startswith("bscope:"):
        if not require_admin(update):
            _deny(update)
            return True
        scope = data.split(":", 1)[1]
        if scope == "all":
            context.user_data["state"] = S_BROADCAST
            await reply(query, "أرسل نص التبليغ الذي سيصل لجميع الطلاب:", None)
        else:
            context.user_data["state"] = S_BROADCAST_SECTION
            await reply(query, "أرسل اسم الشعبة أولاً:", None)
        return True

    if data.startswith("resapp:"):
        if not require_admin(update):
            _deny(update)
            return True
        aid = int(data.split(":", 1)[1])
        with get_session() as s:
            appeal = s.query(Appeal).filter(Appeal.id == aid).first()
            if appeal:
                appeal.resolved = True
                s.commit()
        add_audit(uid, "حل استفسار", f"#{aid}")
        await reply(query, "✅ تعتبر الاستفسار تمت معالجته.", back_admin_kb())
        return True

    if data.startswith("subjmenu:"):
        if not require_admin(update):
            _deny(update)
            return True
        sid = int(data.split(":", 1)[1])
        if role_of(uid) != "manager":
            await reply(query, "🔒 تعديل المواد للمدير فقط.", back_admin_kb())
            return True
        await reply(query, f"إدارة المادة #{sid}:", InlineKeyboardMarkup([
            [InlineKeyboardButton("✅/⏸ تفعيل/إيقاف", callback_data=f"togsub:{sid}")],
            [InlineKeyboardButton("🗑️ حذف", callback_data=f"delsub:{sid}")],
            [InlineKeyboardButton("🔙 المواد", callback_data="adm:subjects")],
        ]))
        return True

    if data.startswith("togsub:"):
        if not require_admin(update, manager=True):
            _deny(update, manager=True)
            return True
        sid = int(data.split(":", 1)[1])
        with get_session() as s:
            subj = s.query(Subject).filter(Subject.id == sid).first()
            if subj:
                subj.active = not subj.active
                s.commit()
        add_audit(uid, "تعديل مادة", f"#{sid}")
        await reply(query, "✅ تم التعديل.", back_admin_kb())
        return True

    if data.startswith("delsub:"):
        if not require_admin(update, manager=True):
            _deny(update, manager=True)
            return True
        sid = int(data.split(":", 1)[1])
        with get_session() as s:
            subj = s.query(Subject).filter(Subject.id == sid).first()
            if subj:
                s.delete(subj)
                s.commit()
        add_audit(uid, "حذف مادة", f"#{sid}")
        await reply(query, "🗑️ حُذفت المادة ودرجاتها المرتبطة.", back_admin_kb())
        return True

    if data == "subj:add":
        if not require_admin(update, manager=True):
            _deny(update, manager=True)
            return True
        context.user_data["state"] = S_ADD_SUBJECT
        await reply(query, "أرسل اسم المادة الجديدة:", None)
        return True

    if data == "sup:add":
        if not require_admin(update, manager=True):
            _deny(update, manager=True)
            return True
        context.user_data["state"] = S_ADD_SUPERVISOR
        await reply(query, "أرسل: معرّف_تليگرام الاسم  (مثال: 123456789 أحمد)", None)
        return True

    if data.startswith("rmsup:"):
        if not require_admin(update, manager=True):
            _deny(update, manager=True)
            return True
        aid = int(data.split(":", 1)[1])
        with get_session() as s:
            adm = s.query(Admin).filter(Admin.id == aid, Admin.role == "supervisor").first()
            if adm:
                s.delete(adm)
                s.commit()
        add_audit(uid, "إزالة مشرف", f"#{aid}")
        await reply(query, "✅ أُزيل المشرف.", back_admin_kb())
        return True

    if data.startswith("delstu:"):
        if not require_admin(update):
            _deny(update)
            return True
        sid = int(data.split(":", 1)[1])
        with get_session() as s:
            st = s.query(Student).filter(Student.id == sid).first()
            if st:
                s.delete(st)
                s.commit()
        add_audit(uid, "حذف طالب", f"#{sid}")
        await reply(query, "🗑️ حُذف الطالب.", back_admin_kb())
        return True

    if data == "archive:yes":
        if not require_admin(update, manager=True):
            _deny(update, manager=True)
            return True
        year = datetime.now().year
        with get_session() as s:
            students = s.query(Student).filter(Student.active.is_(True)).all()
            for st in students:
                st.active = False
                st.school_year = f"{year}/{year + 1}"
                st.code_used = True
            s.commit()
        add_audit(uid, "أرشفة السنة", f"{len(students)} طالباً")
        await reply(query, f"✅ أُرشف {len(students)} طالباً. احتفظت قاعدة البيانات بدرجاتهم.", back_admin_kb())
        return True

    if data.startswith("alist:"):
        if not require_admin(update):
            _deny(update)
            return True
        sid = int(data.split(":", 1)[1])
        with get_session() as s:
            subject = s.query(Subject).filter(Subject.id == sid).first()
            grades = s.query(Grade).filter(
                Grade.subject_id == sid, Grade.published.is_(True)
            ).all()
            rows = [{
                "student_no": g.student.student_no,
                "full_name": g.student.full_name,
                "value": g.final or "—",
            } for g in sorted(grades, key=lambda g: g.student.student_no)]
            name = subject.name if subject else "مادة"
        if not rows:
            await reply(query, "لا توجد درجات منشورة لهذه المادة.", back_admin_kb())
            return True
        pdf = await asyncio.to_thread(generate_grade_list_pdf, rows, name, "الدرجة النهائية")
        await context.bot.send_document(
            chat_id=uid, document=pdf, filename=f"{name}_grades.pdf",
            caption="📄 قائمة الدرجات — للاستخدام الإداري فقط، لا تُشارك مع الطلاب.",
        )
        add_audit(uid, "تصدير قائمة A4", name)
        await reply(query, "✅ أُرسلت القائمة بصيغة PDF.", back_admin_kb())
        return True

    return False


async def handle_message(
    update: Update, context: ContextTypes.DEFAULT_TYPE, state: str
) -> bool:
    uid = update.effective_user.id
    if not require_admin(update):
        _deny(update)
        return True

    if state == S_ADD_STUDENTS:
        data = await _get_upload_bytes(update, context)
        if data is None:
            return True
        method = context.user_data.get("add_method", "excel")
        try:
            if method == "photo":
                items = await asyncio.to_thread(parse_students_image, data)
            else:
                items = await asyncio.to_thread(parse_students_excel, data)
        except Exception as exc:
            await update.message.reply_text(f"❌ تعذّرت قراءة القائمة: {exc}")
            return True
        if not items:
            await update.message.reply_text("⚠️ لم يتم استخراج طلاب. تأكد من وضوح الملف/الصورة أو استخدم Excel.")
            return True
        context.user_data["draft_students"] = items
        await update.message.reply_text(
            await _preview_students(items), reply_markup=confirm_kb("cfmstud", "adm:students")
        )
        return True

    if state == S_ADD_STUDENTS_MANUAL:
        items = parse_students_text(update.message.text or "")
        if not items:
            await update.message.reply_text("⚠️ الصيغة غير صحيحة. مثال: `15 | علي محمد | أ`")
            return True
        context.user_data["draft_students"] = items
        await update.message.reply_text(
            await _preview_students(items), reply_markup=confirm_kb("cfmstud", "adm:students")
        )
        return True

    if state == S_UPLOAD_GRADES:
        data = await _get_upload_bytes(update, context)
        if data is None:
            return True
        method = context.user_data.get("grade_method", "excel")
        key = context.user_data.get("grade_ctx", {}).get("exam_key", "")
        try:
            if method == "photo":
                items = await asyncio.to_thread(parse_grades_image, data)
            else:
                items = await asyncio.to_thread(parse_grades_excel, data)
        except Exception as exc:
            await update.message.reply_text(f"❌ تعذّرت قراءة الدرجات: {exc}")
            return True
        if not items:
            await update.message.reply_text("⚠️ لم يتم استخراج درجات. راجع الملف أو استخدم الإدخال اليدوي.")
            return True
        context.user_data["draft_grades"] = items
        await update.message.reply_text(
            await _preview_grades(items, key), reply_markup=confirm_kb("cfmgrade", "adm:grades")
        )
        return True

    if state == S_UPLOAD_GRADES_MANUAL:
        items = parse_grades_text(update.message.text or "")
        if not items:
            await update.message.reply_text("⚠️ الصيغة غير صحيحة. مثال: `15 | 85`")
            return True
        context.user_data["draft_grades"] = items
        await update.message.reply_text(
            await _preview_grades(items, context.user_data.get("grade_ctx", {}).get("exam_key", "")),
            reply_markup=confirm_kb("cfmgrade", "adm:grades"),
        )
        return True

    if state == S_REISSUE:
        number = "".join(ch for ch in normalize_digits(update.message.text or "") if ch.isdigit())
        with get_session() as s:
            st = s.query(Student).filter(Student.student_no == int(number or 0)).first()
            if not st:
                await update.message.reply_text("❌ لم أجد طالباً بهذا الرقم.")
                return True
            code = generate_code()
            st.code_hash = hash_code(code)
            st.code_hint = code[:3]
            st.code_used = False
            st.telegram_id = None
            st.activated_at = None
            st.failed_attempts = 0
            st.blocked_until = None
            s.commit()
            slip = {"full_name": st.full_name, "section": st.section,
                    "student_no": st.student_no, "code": code}
        add_audit(uid, "إصدار كود جديد", f"#{st.id} — {st.full_name}")
        try:
            pdf = await asyncio.to_thread(generate_code_slips_pdf, [slip])
            await update.message.reply_document(
                document=pdf, filename="new_code.pdf",
                caption=f"🔑 كود جديد للطالب {slip['full_name']}. فُكّ ارتباط الحساب القديم.",
            )
        except Exception as exc:
            await update.message.reply_text(
                f"✅ الكود الجديد حُفظ لكن تعذّر توليد PDF: {exc}\n"
                "راجع الإعدادات ثم أعد المحاولة."
            )
        context.user_data["state"] = None
        return True

    if state == S_EDIT_STUDENT:
        parts = [p.strip() for p in (update.message.text or "").split("|")]
        number = "".join(ch for ch in normalize_digits(parts[0]) if ch.isdigit())
        with get_session() as s:
            st = s.query(Student).filter(Student.student_no == int(number or 0)).first()
            if not st:
                await update.message.reply_text("❌ لم أجد طالباً بهذا الرقم.")
                return True
            if len(parts) > 1 and parts[1].strip():
                st.full_name = parts[1].strip()
            if len(parts) > 2 and parts[2].strip():
                st.section = parts[2].strip()
            s.commit()
            name, section = st.full_name, st.section
        add_audit(uid, "تعديل طالب", f"#{st.id}")
        await update.message.reply_text(f"✅ حُدّث بيانات الطالب: {name} — الشعبة {section}")
        context.user_data["state"] = None
        return True

    if state == S_DELETE_STUDENT:
        number = "".join(ch for ch in normalize_digits(update.message.text or "") if ch.isdigit())
        with get_session() as s:
            st = s.query(Student).filter(Student.student_no == int(number or 0)).first()
            if not st:
                await update.message.reply_text("❌ لم أجد طالباً بهذا الرقم.")
                return True
            sid, name = st.id, st.full_name
        await update.message.reply_text(
            f"تأكيد حذف الطالب {name}؟",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🗑️ حذف", callback_data=f"delstu:{sid}")]]),
        )
        context.user_data["state"] = None
        return True

    if state == S_BROADCAST:
        text = (update.message.text or "").strip()
        if not text:
            return True
        with get_session() as s:
            recipients = [st.telegram_id for st in s.query(Student).filter(
                Student.active.is_(True), Student.telegram_id.isnot(None)
            ).all()]
        await notify(recipients, f"📢 تبليغ رسمي من المدرسة:\n\n{text}", context)
        add_audit(uid, "إشعار جماعي", f"{len(recipients)} طالباً")
        await update.message.reply_text(f"✅ أُرسل التبليغ إلى {len(recipients)} طالباً.")
        context.user_data["state"] = None
        return True

    if state == S_BROADCAST_SECTION:
        section = (update.message.text or "").strip()
        context.user_data["broadcast_section"] = section
        context.user_data["state"] = S_BROADCAST_SECTION_TEXT
        await update.message.reply_text(f"شعبة «{section}» — أرسل الآن نص التبليغ:")
        return True

    if state == S_BROADCAST_SECTION_TEXT:
        text = (update.message.text or "").strip()
        section = context.user_data.get("broadcast_section", "")
        if not text:
            return True
        with get_session() as s:
            recipients = [st.telegram_id for st in s.query(Student).filter(
                Student.active.is_(True),
                Student.section == section,
                Student.telegram_id.isnot(None),
            ).all()]
        await notify(recipients, f"📢 تبليغ رسمي من المدرسة (شعبة {section}):\n\n{text}", context)
        add_audit(uid, "إشعار لشعبة", f"{section} — {len(recipients)} طالباً")
        await update.message.reply_text(f"✅ أُرسل التبليغ إلى {len(recipients)} طالباً في شعبة «{section}».")
        context.user_data["state"] = None
        context.user_data.pop("broadcast_section", None)
        return True

    if state == S_ADD_SUPERVISOR:
        if role_of(uid) != "manager":
            _deny(update, manager=True)
            return True
        parts = (update.message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[0].isdigit():
            await update.message.reply_text("⚠️ الصيغة: `123456789 الاسم`")
            return True
        with get_session() as s:
            count = s.query(Admin).filter(Admin.role == "supervisor").count()
            if count >= 5:
                await update.message.reply_text("⚠️ الحد الأقصى 5 مشرفين.")
                return True
            if s.query(Admin).filter(Admin.telegram_id == int(parts[0])).first():
                await update.message.reply_text("⚠️ هذا المعرّف مضاف مسبقاً.")
                return True
            s.add(Admin(telegram_id=int(parts[0]), name=parts[1].strip(), role="supervisor"))
            s.commit()
        add_audit(uid, "إضافة مشرف", parts[1].strip())
        await update.message.reply_text("✅ أُضيف المشرف.")
        context.user_data["state"] = None
        return True

    if state == S_ADD_SUBJECT:
        if role_of(uid) != "manager":
            _deny(update, manager=True)
            return True
        name = (update.message.text or "").strip()
        with get_session() as s:
            if s.query(Subject).filter(Subject.name == name).first():
                await update.message.reply_text("⚠️ المادة موجودة مسبقاً.")
                return True
            s.add(Subject(name=name, active=True, sort_order=99))
            s.commit()
        add_audit(uid, "إضافة مادة", name)
        await update.message.reply_text(f"✅ أُضيفت مادة «{name}».")
        context.user_data["state"] = None
        return True

    return False
