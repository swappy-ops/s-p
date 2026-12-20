"""Grievances repository — SQLite CRUD for guest concerns."""
from api.utils.time import utcnow

from api.db import get_db
from datetime import datetime


class GrievanceRepository:
    @staticmethod
    def create(grievance_id: str, stay_id: str, gtype: str, message: str,
               severity: str = "medium") -> dict:
        now = utcnow().isoformat()
        with get_db() as conn:
            conn.execute(
                "INSERT INTO grievances (id, stay_id, type, message, severity, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 'open', ?, ?)",
                (grievance_id, stay_id, gtype, message, severity, now, now),
            )
        return {
            "id": grievance_id, "stay_id": stay_id, "type": gtype,
            "message": message, "severity": severity, "status": "open",
            "created_at": now, "updated_at": now,
        }

    @staticmethod
    def get_by_stay(stay_id: str) -> list[dict]:
        with get_db() as conn:
            rows = conn.execute(
                "SELECT * FROM grievances WHERE stay_id = ? ORDER BY created_at DESC",
                (stay_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def get_all(status: str | None = None) -> list[dict]:
        """Staff-wide queue: every grievance, optionally filtered by status,
        annotated with the guest and room it belongs to."""
        sql = (
            "SELECT gr.*, g.name AS guest_name, r.name AS room_name "
            "FROM grievances gr "
            "LEFT JOIN stays s ON gr.stay_id = s.id "
            "LEFT JOIN guests g ON s.guest_id = g.id "
            "LEFT JOIN rooms r ON s.room_id = r.id "
        )
        params: tuple = ()
        if status:
            sql += "WHERE gr.status = ? "
            params = (status,)
        sql += "ORDER BY CASE gr.severity WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, gr.created_at DESC"
        with get_db() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def update_status(grievance_id: str, status: str, resolved_by: str = None) -> dict | None:
        now = utcnow().isoformat()
        with get_db() as conn:
            if resolved_by:
                conn.execute(
                    "UPDATE grievances SET status = ?, resolved_by = ?, resolved_at = ?, updated_at = ? WHERE id = ?",
                    (status, resolved_by, now, now, grievance_id),
                )
            else:
                conn.execute(
                    "UPDATE grievances SET status = ?, updated_at = ? WHERE id = ?",
                    (status, now, grievance_id),
                )
            row = conn.execute("SELECT * FROM grievances WHERE id = ?", (grievance_id,)).fetchone()
        return dict(row) if row else None
