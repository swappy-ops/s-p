#!/usr/bin/env python3
"""Restore sp_v2.db from a backup.

Stops nothing by itself: shut down the app first so no connection holds the
database, then run this. The current database is kept as a safety copy.

Usage:
    python scripts/restore.py backups/sp_v2_20261220_013000.db
    python scripts/restore.py --latest
"""

import os
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("SP_DB_PATH", str(ROOT / "sp_v2.db")))
BACKUP_DIR = Path(os.environ.get("SP_BACKUP_DIR", str(ROOT / "backups")))


def integrity_ok(path: Path) -> bool:
    conn = sqlite3.connect(path)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        return bool(row) and row[0] == "ok"
    finally:
        conn.close()


def restore(backup_path: Path) -> None:
    if not backup_path.exists():
        sys.exit(f"Backup not found: {backup_path}")
    if not integrity_ok(backup_path):
        sys.exit(f"Backup failed integrity check, refusing to restore: {backup_path}")

    if DB_PATH.exists():
        safety = DB_PATH.with_name(f"sp_v2.pre_restore_{datetime.now():%Y%m%d_%H%M%S}.db")
        shutil.copy2(DB_PATH, safety)
        print(f"Current database kept as: {safety}")

    target = sqlite3.connect(DB_PATH)
    source = sqlite3.connect(backup_path)
    try:
        source.backup(target)  # replaces content in place, no stray -wal pairing
    finally:
        target.close()
        source.close()
    print(f"Restored {backup_path} -> {DB_PATH}")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "--latest":
        candidates = sorted(BACKUP_DIR.glob("sp_v2_*.db"), key=lambda p: p.stat().st_mtime)
        if not candidates:
            sys.exit(f"No backups found in {BACKUP_DIR}")
        restore(candidates[-1])
    else:
        restore(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
