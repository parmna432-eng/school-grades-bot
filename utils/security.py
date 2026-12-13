"""توليد الأكواد السرية وتشفيرها ورموز QR"""
from __future__ import annotations

import io
import secrets
import string

import bcrypt
import qrcode
from qrcode.image.styledpil import StyledPilImage

from config import BOT_USERNAME

_ALPHABET = string.ascii_uppercase + string.digits


def generate_code(length: int = 10) -> str:
    """كود سري عشوائي يصعب تخمينه"""
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def hash_code(code: str) -> str:
    return bcrypt.hashpw(code.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_code(code: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(code.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def activation_payload(code: str) -> str:
    """قيمة /start المرفقة برابط التفعيل"""
    return f"code_{code}"


def activation_link(code: str) -> str:
    if BOT_USERNAME:
        return f"https://t.me/{BOT_USERNAME}?start={activation_payload(code)}"
    return code


def qr_png(code: str) -> io.BytesIO:
    """صورة QR: إما رابط تفعيل مباشر أو الكود إن لم يُضبط اسم البوت"""
    img = qrcode.make(activation_link(code), image_factory=StyledPilImage)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf
