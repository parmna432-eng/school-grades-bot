"""توليد ملفات PDF: قصاصات الأكواد وقوائم الدرجات"""
from __future__ import annotations

import io
import os
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from config import ARABIC_FONT_PATH, SCHOOL_NAME
from .security import qr_png

_FONT_NAME = "SchoolArabic"
_font_ready = False


def arabic(text) -> str:
    return get_display(arabic_reshaper.reshape(str(text or "")))


def _font_candidates() -> list[str]:
    candidates = []
    if ARABIC_FONT_PATH:
        candidates.append(ARABIC_FONT_PATH)
    here = Path(__file__).resolve().parent.parent
    candidates += [
        str(here / "assets" / "fonts" / "NotoNaskhArabic-Regular.ttf"),
        str(here / "assets" / "fonts" / "Amiri-Regular.ttf"),
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\arialuni.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    return candidates


def ensure_font() -> str:
    global _font_ready
    if _font_ready:
        return _FONT_NAME
    for path in _font_candidates():
        if path and os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont(_FONT_NAME, path))
                _font_ready = True
                return _FONT_NAME
            except Exception:
                continue
    raise RuntimeError(
        "لم يتم العثور على خط عربي. ضع ملف خط TTF (مثل NotoNaskhArabic-Regular.ttf) "
        "داخل assets/fonts/ أو اضبط ARABIC_FONT_PATH في ملف .env."
    )


def generate_code_slips_pdf(slips: list[dict]) -> io.BytesIO:
    """كل شريحة: الاسم، الصف/الشعبة، رقم الطالب، الكود، رمز QR — جاهزة للقص"""
    ensure_font()
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    cols, rows = 2, 5
    cell_w = width / cols
    cell_h = height / rows

    for index, slip in enumerate(slips):
        if index and index % (cols * rows) == 0:
            c.showPage()
        pos = index % (cols * rows)
        col, row = pos % cols, pos // cols
        x = col * cell_w
        y = height - (row + 1) * cell_h

        c.setLineWidth(0.6)
        c.setStrokeGray(0.45)
        c.roundRect(x + 4 * mm, y + 4 * mm, cell_w - 8 * mm, cell_h - 8 * mm, 3 * mm)

        c.setFillColorRGB(0.1, 0.1, 0.1)
        c.setFont(_FONT_NAME, 10)
        c.drawCentredString(x + cell_w / 2, y + cell_h - 14 * mm, arabic(SCHOOL_NAME))
        c.setFont(_FONT_NAME, 9)
        c.drawCentredString(x + cell_w / 2, y + cell_h - 22 * mm, arabic("كود تفعيل الطالب — سري"))

        c.setFont(_FONT_NAME, 11)
        c.drawCentredString(x + cell_w / 2, y + cell_h - 34 * mm, arabic(slip.get("full_name", "")))
        c.setFont(_FONT_NAME, 8)
        section = slip.get("section") or "السادس العلمي"
        c.drawCentredString(
            x + cell_w / 2, y + cell_h - 42 * mm,
            arabic(f"الشعبة: {section} | رقم الطالب: {slip.get('student_no', '')}"),
        )

        c.setFont("Courier-Bold", 15)
        c.drawCentredString(x + cell_w / 2, y + cell_h - 56 * mm, slip.get("code", ""))

        qr = qr_png(slip.get("code", ""))
        qr_size = 30 * mm
        c.drawImage(ImageReader(qr), x + cell_w / 2 - qr_size / 2, y + 8 * mm, qr_size, qr_size)

        c.setFont(_FONT_NAME, 7)
        c.drawCentredString(
            x + cell_w / 2, y + 6 * mm,
            arabic("امسح الرمز أو أدخل الكود مرة واحدة فقط"),
        )
    c.save()
    buf.seek(0)
    return buf


def generate_grade_list_pdf(
    rows: list[dict], subject_name: str, exam_label: str, section: str = ""
) -> io.BytesIO:
    """قائمة A4 رسمية للاستخدام الإداري فقط"""
    ensure_font()
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    def header(y: float):
        c.setFont(_FONT_NAME, 15)
        c.drawCentredString(width / 2, y, arabic(SCHOOL_NAME))
        c.setFont(_FONT_NAME, 11)
        c.drawCentredString(width / 2, y - 7 * mm, arabic(f"قائمة الدرجات — {subject_name} — {exam_label}"))
        if section:
            c.drawCentredString(width / 2, y - 13 * mm, arabic(f"الشعبة: {section}"))
        c.setLineWidth(0.8)
        c.line(18 * mm, y - 17 * mm, width - 18 * mm, y - 17 * mm)
        c.setFont(_FONT_NAME, 9)
        c.drawString(20 * mm, y - 24 * mm, arabic("رقم الطالب"))
        c.drawString(55 * mm, y - 24 * mm, arabic("اسم الطالب"))
        c.drawRightString(width - 20 * mm, y - 24 * mm, arabic("الدرجة"))

    y = height - 20 * mm
    header(y)
    y -= 34 * mm

    for row in rows:
        if y < 20 * mm:
            c.showPage()
            y = height - 20 * mm
            header(y)
            y -= 34 * mm
        c.setFont(_FONT_NAME, 9)
        c.drawString(20 * mm, y, str(row.get("student_no", "")))
        c.drawString(55 * mm, y, arabic(row.get("full_name", "")))
        c.drawRightString(width - 20 * mm, y, str(row.get("value", "")))
        c.setStrokeGray(0.85)
        c.line(18 * mm, y - 3 * mm, width - 18 * mm, y - 3 * mm)
        y -= 8 * mm

    c.save()
    buf.seek(0)
    return buf
