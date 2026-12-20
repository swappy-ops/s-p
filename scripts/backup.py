#!/usr/bin/env python3
"""Nightly backup of sp_v2.db.

Uses SQLite's online backup API, which is safe against a live WAL-mode
database (shutil.copy2 can silently miss -wal contents). Designed to be
run via systemd timer or cron.

Usage:
    python scripts/backup.py
"""

import os
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = os.environ.get("SP_DB_PATH", str(Path(__file__).resolve().parent.parent / "sp_v2.db"))
BACKUP_DIR = Path(os.environ.get("SP_BACKUP_DIR", str(Path(__file__).resolve().parent.parent / "backups")))


def backup():
    """Snapshot the database into the backup directory with a timestamp."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"sp_v2_{timestamp}.db"

    if not Path(DB_PATH).exists():
        print(f"Database not found at {DB_PATH}")
        return

    source = sqlite3.connect(DB_PATH)
    target = sqlite3.connect(backup_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    print(f"Backup created: {backup_path}")

    # Clean up backups older than 30 days
    cutoff = datetime.now().timestamp() - (30 * 86400)
    for f in BACKUP_DIR.glob("sp_v2_*.db"):
        if f.stat().st_mtime < cutoff:
            f.unlink()
            print(f"  Removed old backup: {f.name}")


if __name__ == "__main__":
    backup()
