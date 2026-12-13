"""استيراد قوائم الطلاب والدرجات من Excel أو صور أو إدخال يدوي"""
from __future__ import annotations

import io
import re

import pandas as pd
from PIL import Image

from .grades import normalize_digits

_ARABIC_DIGITS_RE = re.compile(r"^\d+$")


def _clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return normalize_digits(value).strip()


def _find_col(df: pd.DataFrame, *keywords: str):
    for col in df.columns:
        name = str(col).strip().lower()
        if any(k.lower() in name for k in keywords):
            return col
    return None


def _rows_from_excel(data: bytes) -> list[list[str]]:
    df = pd.read_excel(io.BytesIO(data), dtype=str, engine="openpyxl")
    df = df.dropna(how="all").dropna(axis=1, how="all")
    return [[_clean(c) for c in row] for row in df.itertuples(index=False, name=None)]


def parse_students_excel(data: bytes) -> list[dict]:
    rows = _rows_from_excel(data)
    if not rows:
        return []
    header = rows[0]
    num_col = next((i for i, c in enumerate(header) if any(k in c for k in ("رقم", "الطالب", "no", "number", "id"))), None)
    name_col = next((i for i, c in enumerate(header) if any(k in c for k in ("اسم", "name"))), None)
    sec_col = next((i for i, c in enumerate(header) if any(k in c for k in ("شعبة", "section", "صف", "فرع"))), None)
    if num_col is None and name_col is None:
        body = rows
        num_col, name_col, sec_col = 0, 1, (2 if len(header) > 2 else None)
    else:
        body = rows[1:]
    result = []
    for row in body:
        number = row[num_col] if num_col is not None and num_col < len(row) else ""
        number = re.sub(r"\D", "", number)
        name = row[name_col] if name_col is not None and name_col < len(row) else ""
        section = row[sec_col] if sec_col is not None and sec_col < len(row) else ""
        if name and number:
            result.append({"student_no": int(number), "full_name": name, "section": section})
    return result


def parse_grades_excel(data: bytes) -> list[dict]:
    rows = _rows_from_excel(data)
    if not rows:
        return []
    header = rows[0]
    num_col = next((i for i, c in enumerate(header) if any(k in c for k in ("رقم", "الطالب", "no", "number", "id"))), None)
    grade_col = next((i for i, c in enumerate(header) if any(k in c for k in ("درجة", "علامة", "grade", "mark", "degree"))), None)
    if num_col is None and grade_col is None:
        body = rows
        num_col, grade_col = 0, len(header) - 1
    else:
        body = rows[1:]
    result = []
    for row in body:
        number = row[num_col] if num_col is not None and num_col < len(row) else ""
        number = re.sub(r"\D", "", number)
        grade = row[grade_col] if grade_col is not None and grade_col < len(row) else ""
        if number and grade:
            result.append({"student_no": int(number), "value": grade})
    return result


def parse_students_text(text: str) -> list[dict]:
    result = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"[|،,]|\t|\s{2,}", line) if p.strip()]
        if len(parts) < 2:
            parts = line.split(None, 1)
        if len(parts) < 2:
            continue
        number = re.sub(r"\D", "", parts[0])
        name = parts[1].strip()
        section = parts[2].strip() if len(parts) > 2 else ""
        if number and name:
            result.append({"student_no": int(number), "full_name": name, "section": section})
    return result


def parse_grades_text(text: str) -> list[dict]:
    result = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"[|،,]|\t|\s{2,}", line) if p.strip()]
        if len(parts) < 2:
            parts = line.split()
        if len(parts) < 2:
            continue
        number = re.sub(r"\D", "", parts[0])
        value = parts[-1].strip()
        if number and value:
            result.append({"student_no": int(number), "value": value})
    return result


def ocr_image(image_bytes: bytes) -> str:
    """قراءة الصورة عبر Tesseract (العربية + الإنجليزية). قد تُخطئ — إلزام المراجعة البشرية."""
    import pytesseract

    image = Image.open(io.BytesIO(image_bytes))
    return pytesseract.image_to_string(image, lang="ara+eng")


def parse_students_image(image_bytes: bytes) -> list[dict]:
    return parse_students_text(ocr_image(image_bytes))


def parse_grades_image(image_bytes: bytes) -> list[dict]:
    return parse_grades_text(ocr_image(image_bytes))
