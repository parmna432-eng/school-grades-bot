"""إعدادات البوت — تُقرأ من متغيرات البيئة / ملف .env"""
from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int = 0) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
MANAGER_TELEGRAM_ID: int = _int("MANAGER_TELEGRAM_ID", 0)
MANAGER_USERNAME: str = os.getenv("MANAGER_USERNAME", "").lstrip("@").lower()
BOT_USERNAME: str = os.getenv("BOT_USERNAME", "").lstrip("@")
SCHOOL_NAME: str = os.getenv("SCHOOL_NAME", "مدرسة السادس العلمي")
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///school_bot.db")

MAX_ATTEMPTS: int = _int("MAX_ATTEMPTS", 3)
BLOCK_MINUTES: int = _int("BLOCK_MINUTES", 60)

ANNUAL_WEIGHT: float = _float("ANNUAL_WEIGHT", 0.5)
FINAL_WEIGHT: float = _float("FINAL_WEIGHT", 0.5)

ARABIC_FONT_PATH: str = os.getenv("ARABIC_FONT_PATH", "")
BACKUP_DIR: str = os.getenv("BACKUP_DIR", "backups")
BACKUP_INTERVAL_HOURS: int = _int("BACKUP_INTERVAL_HOURS", 24)

WELCOME_MESSAGE: str = os.getenv(
    "WELCOME_MESSAGE", "أهلاً وسهلاً بك في بوت الدرجات المدرسي 🎓"
)

# المواد الأساسية للسادس العلمي — يمكن للمدير تعديلها من لوحة الإدارة
DEFAULT_SUBJECTS: list[str] = [
    "التربية الإسلامية",
    "اللغة العربية",
    "اللغة الإنجليزية",
    "الرياضيات",
    "الفيزياء",
    "الكيمياء",
    "الأحياء",
]

# أنواع الامتحانات / الدرجات
EXAM_TYPES: list[tuple[str, str]] = [
    ("month1", "الشهر الأول"),
    ("month2", "الشهر الثاني"),
    ("term1", "معدل الفصل الأول"),
    ("midterm", "امتحان نصف السنة"),
    ("month3", "الشهر الثالث"),
    ("month4", "الشهر الرابع"),
    ("term2", "معدل الفصل الثاني"),
    ("final_exam", "الامتحان النهائي"),
]

EXAM_LABELS: dict[str, str] = dict(EXAM_TYPES)

# الرموز الرسمية المعتمدة
OFFICIAL_SYMBOLS: set[str] = {"غ", "م", "معفى", "معفى عام", "ناقص"}
