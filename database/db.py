"""إدارة الجلسات وتهيئة قاعدة البيانات"""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from config import DATABASE_URL, DEFAULT_SUBJECTS, MANAGER_TELEGRAM_ID
from .models import Base, Subject, Admin

_is_sqlite = DATABASE_URL.startswith("sqlite")

_engine_kwargs: dict = {"pool_pre_ping": True}
if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **_engine_kwargs)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


def get_session() -> Session:
    return SessionLocal()


def init_db() -> None:
    Base.metadata.create_all(engine)
    with get_session() as session:
        for index, name in enumerate(DEFAULT_SUBJECTS):
            exists = session.query(Subject).filter(Subject.name == name).first()
            if not exists:
                session.add(Subject(name=name, active=True, sort_order=index))
        if MANAGER_TELEGRAM_ID:
            manager = session.query(Admin).filter(
                Admin.telegram_id == MANAGER_TELEGRAM_ID
            ).first()
            if not manager:
                session.add(Admin(
                    telegram_id=MANAGER_TELEGRAM_ID, name="المدير الرئيسي", role="manager"
                ))
            elif manager.role != "manager":
                manager.role = "manager"
        session.commit()
