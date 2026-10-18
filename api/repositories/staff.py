"""Staff repository — raw SQLite, no ORM."""

from api.db import get_db


class StaffRepository:
    @staticmethod
    def authenticate(staff_id: str, pin: str) -> dict | None:
        """Authenticate staff by ID and PIN."""
        from api.security import verify_pin
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM staff WHERE id = ? AND is_active = 1",
                (staff_id,),
            ).fetchone()
            if not row:
                return None
            staff = dict(row)
            ok, replacement_hash = verify_pin(pin, staff.get("pin"), staff.get("pin_hash"))
            if not ok:
                return None
            if replacement_hash:
                conn.execute("UPDATE staff SET pin_hash = ?, pin = NULL WHERE id = ?", (replacement_hash, staff_id))
            return {k: staff[k] for k in ("id", "name", "role", "phone", "is_active") if k in staff}

    @staticmethod
    def get_by_id(staff_id: str) -> dict | None:
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM staff WHERE id = ? AND is_active = 1",
                (staff_id,),
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def list_all() -> list[dict]:
        with get_db() as conn:
            rows = conn.execute(
                "SELECT id, name, role, phone, photo_url, whatsapp, display_order, is_active "
                "FROM staff WHERE is_active = 1 ORDER BY name"
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def set_pin(staff_id: str, pin: str) -> bool:
        from api.security import hash_pin
        with get_db() as conn:
            cursor = conn.execute(
                "UPDATE staff SET pin_hash = ?, pin = NULL WHERE id = ? AND is_active = 1",
                (hash_pin(pin), staff_id),
            )
            return cursor.rowcount == 1

    @staticmethod
    def get_active_id(staff_id: str) -> str | None:
        with get_db() as conn:
            row = conn.execute("SELECT id FROM staff WHERE id = ? AND is_active = 1", (staff_id,)).fetchone()
            return row["id"] if row else None
