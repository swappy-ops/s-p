"""Transactional check-in and checkout operations."""
from api.utils.time import utcnow

import uuid
from datetime import datetime

from api.db import get_db
from api.repositories.tokens import TokenRepository


class StayService:
    @staticmethod
    def checkin(guest_id: str, room_id: str, staff_name: str,
                notes: str = None, bed_id: str = None, expected_checkout: str = None) -> dict:
        """Atomically allocate the room/bed, booking number, stay and portal token."""
        check_in = utcnow().isoformat()
        stay_id = f"stay_{utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:10]}"
        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            room = conn.execute("SELECT * FROM rooms WHERE id = ? AND is_active = 1", (room_id,)).fetchone()
            guest = conn.execute("SELECT id, name FROM guests WHERE id = ? AND is_deleted = 0", (guest_id,)).fetchone()
            if not room:
                raise ValueError("Room not found or inactive")
            if not guest:
                raise ValueError("Guest not found")
            if room["type"] == "private":
                if bed_id:
                    raise ValueError("Private rooms are not assigned by bed")
                occupied = conn.execute("SELECT 1 FROM stays WHERE room_id = ? AND status = 'active'", (room_id,)).fetchone()
                if occupied:
                    raise ValueError("Room is already occupied")
            else:
                if not bed_id:
                    raise ValueError("Select an available bed")
                bed = conn.execute(
                    "SELECT id FROM beds WHERE id = ? AND room_id = ? AND is_active = 1 AND is_occupied = 0",
                    (bed_id, room_id),
                ).fetchone()
                active = conn.execute("SELECT 1 FROM stays WHERE bed_id = ? AND status = 'active'", (bed_id,)).fetchone()
                if not bed or active:
                    raise ValueError("Bed is not available in this room")
            booking_number = conn.execute("SELECT COALESCE(MAX(booking_number), 0) + 1 FROM stays").fetchone()[0]
            conn.execute(
                "INSERT INTO stays (id, guest_id, room_id, bed_id, check_in, checked_in_by, notes, booking_number, expected_checkout) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (stay_id, guest_id, room_id, bed_id, check_in, staff_name, notes, booking_number, expected_checkout),
            )
            if bed_id:
                conn.execute("UPDATE beds SET is_occupied = 1 WHERE id = ?", (bed_id,))
            token = TokenRepository.create(stay_id, guest["name"], room["name"], conn=conn)
            row = conn.execute(
                "SELECT s.*, g.name as guest_name, g.phone as guest_phone, r.name as room_name "
                "FROM stays s JOIN guests g ON s.guest_id = g.id JOIN rooms r ON s.room_id = r.id WHERE s.id = ?",
                (stay_id,),
            ).fetchone()
            stay = dict(row)
            stay["token"] = token["token"]
            return stay

    @staticmethod
    def checkout(stay_id: str, staff_name: str) -> dict | None:
        """Close a stay and create its room charge exactly once in one transaction."""
        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT s.*, r.base_price, g.name as guest_name, g.phone as guest_phone, r.name as room_name "
                "FROM stays s JOIN rooms r ON s.room_id = r.id JOIN guests g ON s.guest_id = g.id WHERE s.id = ?",
                (stay_id,),
            ).fetchone()
            if not row:
                return None
            if row["status"] == "active":
                check_out = utcnow()
                nights = max(1, (check_out - datetime.fromisoformat(row["check_in"])).days)
                charge = nights * row["base_price"] * (1 - (row["discount_pct"] or 0) / 100)
                conn.execute(
                    "UPDATE stays SET check_out = ?, num_nights = ?, room_charge = ?, status = 'checked_out', checked_out_by = ? WHERE id = ? AND status = 'active'",
                    (check_out.isoformat(), nights, charge, staff_name, stay_id),
                )
                if charge > 0:
                    conn.execute(
                        "INSERT INTO ledger_entries (id, stay_id, entry_type, description, amount, created_by) "
                        "SELECT ?, ?, 'room', ?, ?, ? WHERE NOT EXISTS "
                        "(SELECT 1 FROM ledger_entries WHERE stay_id = ? AND entry_type = 'room')",
                        (f"ledger_{uuid.uuid4().hex}", stay_id, f"Room charge: {nights} night(s)", charge, staff_name, stay_id),
                    )
                if row["bed_id"]:
                    conn.execute("UPDATE beds SET is_occupied = 0 WHERE id = ?", (row["bed_id"],))
                conn.execute("UPDATE guest_portal_tokens SET active = 0 WHERE stay_id = ?", (stay_id,))
            elif row["status"] != "checked_out":
                raise ValueError("Stay is not active")
            result = conn.execute(
                "SELECT s.*, g.name as guest_name, g.phone as guest_phone, r.name as room_name "
                "FROM stays s JOIN guests g ON s.guest_id = g.id JOIN rooms r ON s.room_id = r.id WHERE s.id = ?",
                (stay_id,),
            ).fetchone()
            return dict(result) if result else None
