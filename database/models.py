"""نماذج قاعدة البيانات"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Admin(Base):
    """مدير رئيسي واحد + حتى 5 مشرفين"""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="supervisor")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    section: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    student_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)

    # الكود السري مخزّن كـ bcrypt hash فقط — لا يمكن استرجاعه
    code_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    code_hint: Mapped[str] = mapped_column(String(6), nullable=False, default="")
    code_used: Mapped[bool] = mapped_column(Boolean, default=False)
    code_created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    telegram_id: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True, index=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    active: Mapped[bool] = mapped_column(Boolean, default=True)
    school_year: Mapped[str] = mapped_column(String(20), nullable=False, default="2025/2026")

    grades: Mapped[list["Grade"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    views: Mapped[list["ViewLog"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    appeals: Mapped[list["Appeal"]] = relationship(back_populates="student", cascade="all, delete-orphan")


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Grade(Base):
    """درجات طالب في مادة واحدة. تُخزّن كنصوص لدعم الرموز الرسمية (غ/م/معفى)."""

    __tablename__ = "grades"
    __table_args__ = (UniqueConstraint("student_id", "subject_id", name="uq_student_subject"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)

    month1: Mapped[str | None] = mapped_column(String(20), nullable=True)
    month2: Mapped[str | None] = mapped_column(String(20), nullable=True)
    term1: Mapped[str | None] = mapped_column(String(20), nullable=True)
    midterm: Mapped[str | None] = mapped_column(String(20), nullable=True)
    month3: Mapped[str | None] = mapped_column(String(20), nullable=True)
    month4: Mapped[str | None] = mapped_column(String(20), nullable=True)
    term2: Mapped[str | None] = mapped_column(String(20), nullable=True)
    annual: Mapped[str | None] = mapped_column(String(20), nullable=True)
    final_exam: Mapped[str | None] = mapped_column(String(20), nullable=True)
    final: Mapped[str | None] = mapped_column(String(20), nullable=True)

    published: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_by: Mapped[str] = mapped_column(String(150), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    student: Mapped[Student] = relationship(back_populates="grades")
    subject: Mapped[Subject] = relationship()


class ViewLog(Base):
    """إشعار الاستلام: تاريخ ووقت اطلاع الطالب على درجته"""

    __tablename__ = "view_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    student: Mapped[Student] = relationship(back_populates="views")


class Appeal(Base):
    """استفسار / اعتراض على درجة"""

    __tablename__ = "appeals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    student: Mapped[Student] = relationship(back_populates="appeals")
    subject: Mapped[Subject | None] = relationship()


class AuditLog(Base):
    """سجل الرقابة: كل تعديل/حذف باسم المشرف"""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_name: Mapped[str] = mapped_column(String(150), default="")
    action: Mapped[str] = mapped_column(String(120), default="")
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
