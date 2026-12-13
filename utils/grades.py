"""حساب الدرجات وعرضها — يدعم الرموز الرسمية"""
from __future__ import annotations

from typing import Any, Mapping

from config import ANNUAL_WEIGHT, FINAL_WEIGHT, EXAM_LABELS

NOT_PUBLISHED = "لم تُعلن بعد"
UNDER_REVIEW = "قيد التصحيح"


def normalize_digits(value: Any) -> str:
    """تحويل الأرقام العربية/الفارسية إلى غربية"""
    if value is None:
        return ""
    text = str(value).strip()
    arabic = "٠١٢٣٤٥٦٧٨٩"
    persian = "۰۱۲۳۴۵۶۷۸۹"
    for i, ch in enumerate(arabic):
        text = text.replace(ch, str(i))
    for i, ch in enumerate(persian):
        text = text.replace(ch, str(i))
    return text


def to_float(value: Any) -> float | None:
    text = normalize_digits(value).replace("٪", "").replace("%", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _fmt(number: float | None) -> str | None:
    if number is None:
        return None
    rounded = round(number + 1e-9, 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.2f}"


def _average(*values: Any) -> str | None:
    nums = [n for n in (to_float(v) for v in values) if n is not None]
    return _fmt(sum(nums) / len(nums)) if nums else None


def is_symbol(value: Any) -> bool:
    text = normalize_digits(value)
    return bool(text) and to_float(text) is None


def compute(existing: Mapping[str, Any]) -> dict[str, str | None]:
    """حساب المشتقات: الفصل الأول/الثاني، السعي السنوي، الدرجة النهائية.
    يُبقي على الرموز الرسمية كما هي ولا يعاملها كأصفار."""
    result: dict[str, str | None] = {}
    for field in (
        "month1", "month2", "term1", "midterm", "month3", "month4",
        "term2", "annual", "final_exam", "final",
    ):
        raw = existing.get(field)
        result[field] = normalize_digits(raw) if raw not in (None, "") else None

    if not result["term1"]:
        result["term1"] = _average(result["month1"], result["month2"])
    if not result["term2"]:
        result["term2"] = _average(result["month3"], result["month4"])
    if not result["annual"]:
        result["annual"] = _average(result["term1"], result["midterm"], result["term2"])
    if not result["final"]:
        annual = to_float(result["annual"])
        final_exam = to_float(result["final_exam"])
        if annual is not None and final_exam is not None:
            total_weight = ANNUAL_WEIGHT + FINAL_WEIGHT
            if total_weight > 0:
                result["final"] = _fmt(
                    (annual * ANNUAL_WEIGHT + final_exam * FINAL_WEIGHT) / total_weight
                )
        elif result["final_exam"]:
            # امتحان نهائي برمز رسمي (غ/م/معفى) يُعرض كما هو
            if is_symbol(result["final_exam"]):
                result["final"] = result["final_exam"]
    return result


def display(value: str | None, show_progress: bool = True) -> str:
    if value:
        return value
    return UNDER_REVIEW if show_progress else NOT_PUBLISHED


def build_card(subject_name: str, values: Mapping[str, str | None]) -> str:
    """بطاقة الدرجات الكاملة"""
    order = [
        "month1", "month2", "term1", "midterm", "month3", "month4",
        "term2", "annual", "final_exam", "final",
    ]
    lines = [f"📘 *{subject_name}* — بطاقة الدرجات", ""]
    for key in order:
        label = EXAM_LABELS.get(key, key)
        mark = "⭐" if key in ("annual", "final") else "•"
        lines.append(f"{mark} {label}: {display(values.get(key))}")
    lines.append("")
    lines.append("ℹ️ غ = غائب | م = مؤجل | معفى = إعفاء")
    return "\n".join(lines)
