"""نسخ احتياطي تلقائي لقاعدة البيانات"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from config import BACKUP_DIR, DATABASE_URL


def make_backup() -> Path:
    folder = Path(BACKUP_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if DATABASE_URL.startswith("sqlite"):
        db_path = DATABASE_URL.split(":///", 1)[-1]
        target = folder / f"school_bot_{stamp}.db"
        source = Path(db_path)
        if not source.is_absolute():
            source = Path.cwd() / source
        shutil.copy2(source, target)
        return target

    if DATABASE_URL.startswith("postgres"):
        target = folder / f"school_bot_{stamp}.sql"
        with open(target, "wb") as out:
            subprocess.run(["pg_dump", DATABASE_URL], stdout=out, check=True)
        return target

    raise RuntimeError("نوع قاعدة البيانات غير مدعوم للنسخ الاحتياطي التلقائي")


def cleanup_old_backups(keep: int = 30) -> None:
    folder = Path(BACKUP_DIR)
    if not folder.exists():
        return
    files = sorted(folder.glob("school_bot_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[keep:]:
        try:
            old.unlink()
        except OSError:
            pass
