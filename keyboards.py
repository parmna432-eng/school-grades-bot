"""لوحات الأزرار الثابتة"""
from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from config import EXAM_TYPES


def _kb(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(rows)


def main_menu(is_admin: bool, is_manager: bool, is_student: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if is_student:
        rows.append([InlineKeyboardButton("📊 درجاتي", callback_data="stu:grades")])
    if is_admin:
        rows.append([InlineKeyboardButton("⚙️ لوحة الإدارة", callback_data="adm:menu")])
    if not is_student and not is_admin:
        rows.append([InlineKeyboardButton("🔑 تفعيل الحساب", callback_data="act:start")])
    rows.append([InlineKeyboardButton("ℹ️ تعليمات", callback_data="help")])
    return _kb(rows)


def activation_kb() -> InlineKeyboardMarkup:
    return _kb([[InlineKeyboardButton("🔑 تفعيل الحساب", callback_data="act:start")]])


def student_home_kb() -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("📊 درجاتي", callback_data="stu:grades")],
        [InlineKeyboardButton("✉️ استفسار عام", callback_data="ap:general")],
    ])


def subjects_kb(subjects) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(f"📘 {s.name}", callback_data=f"gsub:{s.id}")]
        for s in subjects
    ]
    rows.append([InlineKeyboardButton("🏠 الرئيسية", callback_data="home")])
    return _kb(rows)


def subject_card_kb(subject_id: int) -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("⚠️ استفسار / اعتراض", callback_data=f"ap:{subject_id}")],
        [InlineKeyboardButton("🔙 المواد", callback_data="stu:grades")],
        [InlineKeyboardButton("🏠 الرئيسية", callback_data="home")],
    ])


def admin_main_kb(is_manager: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("👥 إدارة الطلاب", callback_data="adm:students")],
        [InlineKeyboardButton("📥 رفع الدرجات", callback_data="adm:grades")],
        [InlineKeyboardButton("🚀 نشر الدرجات", callback_data="adm:publish")],
        [InlineKeyboardButton("📄 قوائم A4", callback_data="adm:lists")],
        [InlineKeyboardButton("🔑 الأكواد وقصاصاتها", callback_data="adm:codes")],
        [InlineKeyboardButton("📢 إشعارات", callback_data="adm:broadcast")],
        [InlineKeyboardButton("✉️ الاستفسارات", callback_data="adm:appeals")],
        [InlineKeyboardButton("📚 المواد", callback_data="adm:subjects")],
    ]
    if is_manager:
        rows.append([InlineKeyboardButton("🛡️ المشرفون", callback_data="adm:supervisors")])
    rows.append([InlineKeyboardButton("📜 سجل الرقابة", callback_data="adm:audit")])
    if is_manager:
        rows += [
            [InlineKeyboardButton("💾 نسخة احتياطية", callback_data="adm:backup")],
            [InlineKeyboardButton("🎓 ترحيل/أرشفة السنة", callback_data="adm:archive")],
        ]
    rows.append([InlineKeyboardButton("🏠 الرئيسية", callback_data="home")])
    return _kb(rows)


def students_menu_kb() -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("➕ إضافة طلاب", callback_data="adm:add_students")],
        [InlineKeyboardButton("🔍 عرض الطلاب", callback_data="adm:list_students")],
        [InlineKeyboardButton("🔁 إصدار كود جديد لطالب", callback_data="adm:reissue")],
        [InlineKeyboardButton("✏️ تعديل طالب", callback_data="adm:edit_student")],
        [InlineKeyboardButton("🗑️ حذف طالب", callback_data="adm:delete_student")],
        [InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="adm:menu")],
    ])


def add_students_method_kb() -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("📗 ملف Excel", callback_data="smethod:excel")],
        [InlineKeyboardButton("🖼️ صورة مطبوعة", callback_data="smethod:photo")],
        [InlineKeyboardButton("⌨️ إدخال يدوي", callback_data="smethod:manual")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="adm:students")],
    ])


def upload_method_kb() -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("📗 ملف Excel", callback_data="gmethod:excel")],
        [InlineKeyboardButton("🖼️ صورة مطبوعة", callback_data="gmethod:photo")],
        [InlineKeyboardButton("⌨️ إدخال يدوي", callback_data="gmethod:manual")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="adm:grades")],
    ])


def subjects_pick_kb(subjects, prefix: str = "gsubpick") -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(s.name, callback_data=f"{prefix}:{s.id}")] for s in subjects]
    rows.append([InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="adm:menu")])
    return _kb(rows)


def exam_type_kb(subject_id: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(label, callback_data=f"gexam:{subject_id}:{key}")]
        for key, label in EXAM_TYPES
    ]
    rows.append([InlineKeyboardButton("🔙 المواد", callback_data="adm:grades")])
    return _kb(rows)


def confirm_kb(yes: str, no: str) -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("✅ اعتماد وحفظ", callback_data=yes)],
        [InlineKeyboardButton("❌ إلغاء", callback_data=no)],
    ])


def publish_kb(subject_id: int) -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("🚀 نشر الآن وإشعار الطلاب", callback_data=f"pubnow:{subject_id}")],
        [InlineKeyboardButton("⏳ حفظ بدون نشر", callback_data="adm:menu")],
    ])


def broadcast_scope_kb() -> InlineKeyboardMarkup:
    return _kb([
        [InlineKeyboardButton("👥 جميع الطلاب", callback_data="bscope:all")],
        [InlineKeyboardButton("🏫 شعبة محددة", callback_data="bscope:section")],
        [InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="adm:menu")],
    ])


def back_admin_kb() -> InlineKeyboardMarkup:
    return _kb([[InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="adm:menu")]])
