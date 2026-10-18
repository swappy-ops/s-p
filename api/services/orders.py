"""Order service — business logic for orders.

Handles:
- Creating orders with items
- Updating order status
- Auto-creating ledger entries when orders are served
"""
from api.utils.time import utcnow

import uuid
import math
import hashlib
import json
from datetime import datetime
from api.repositories.orders import OrderRepository


class OrderService:
    @staticmethod
    def create_order(order_type: str, stay_id: str = None, guest_id: str = None,
                     table_label: str = None, notes: str = None,
                     items: list[dict] = None, idempotency_key: str = None,
                     created_by: str = None) -> dict:
        """Create an order with items. Items is a list of {menu_item_id, quantity, notes}."""
        from api.db import get_db
        if order_type not in {"room", "cafe"}:
            raise ValueError("Invalid order type")
        if not items:
            raise ValueError("Add at least one menu item")
        if not idempotency_key or len(idempotency_key) < 16 or len(idempotency_key) > 100:
            raise ValueError("A unique order idempotency key is required")
        if order_type == "room" and not stay_id:
            raise ValueError("A room order requires a stay")
        if order_type == "cafe" and not table_label:
            table_label = "Cafe"
        request_body = {
            "order_type": order_type,
            "stay_id": stay_id,
            "guest_id": guest_id,
            "table_label": table_label,
            "notes": notes,
            "items": [{"menu_item_id": item.get("menu_item_id"), "quantity": item.get("quantity", 1), "notes": item.get("notes")} for item in items],
        }
        request_hash = hashlib.sha256(json.dumps(request_body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        order_id = None
        total = 0.0
        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute("SELECT id, request_hash FROM orders WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
            if prior:
                if not prior["request_hash"] or prior["request_hash"] != request_hash:
                    raise ValueError("Idempotency key was already used for a different order")
                order_id = prior["id"]
            else:
                if order_type == "room":
                    stay = conn.execute("SELECT status FROM stays WHERE id = ?", (stay_id,)).fetchone()
                    if not stay or stay["status"] != "active":
                        raise ValueError("Active stay not found")
                validated = []
                for item in items:
                    menu_id = str(item.get("menu_item_id", ""))
                    quantity = item.get("quantity", 1)
                    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1 or quantity > 50:
                        raise ValueError("Quantity must be a whole number between 1 and 50")
                    menu_item = conn.execute(
                        "SELECT id, name, price FROM menu_items WHERE id = ? AND is_deleted = 0 AND is_available = 1",
                        (menu_id,),
                    ).fetchone()
                    if not menu_item:
                        raise ValueError(f"Menu item is unavailable: {menu_id}")
                    subtotal = float(menu_item["price"]) * quantity
                    if not math.isfinite(subtotal) or subtotal <= 0:
                        raise ValueError("Menu item has an invalid price")
                    validated.append((menu_item, quantity, subtotal, item.get("notes")))
                    total += subtotal
                if total <= 0:
                    raise ValueError("Order total must be greater than zero")
                order_id = f"ord_{uuid.uuid4().hex}"
                conn.execute(
                    "INSERT INTO orders (id, order_type, stay_id, guest_id, table_label, status, total, notes, idempotency_key, request_hash) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)",
                    (order_id, order_type, stay_id, guest_id, table_label, total, notes, idempotency_key, request_hash),
                )
                for menu_item, quantity, subtotal, item_notes in validated:
                    conn.execute(
                        "INSERT INTO order_items (id, order_id, menu_item_id, item_name, item_price, quantity, subtotal, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (f"oi_{uuid.uuid4().hex}", order_id, menu_item["id"], menu_item["name"], menu_item["price"], quantity, subtotal, item_notes),
                    )
        return OrderRepository.get_by_id(order_id)

    @staticmethod
    def update_status(order_id: str, new_status: str, created_by: str = None) -> dict:
        """Update order status. If served and room order, create ledger entry."""
        order = OrderRepository.get_by_id(order_id)
        if not order:
            return None

        from api.db import get_db
        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not row:
                return None
            if row["status"] == new_status:
                return OrderRepository.get_by_id(order_id)
            if row["status"] not in {"pending", "preparing"} or new_status not in {"preparing", "served", "cancelled"}:
                raise ValueError("Invalid order status transition")
            conn.execute("UPDATE orders SET status = ?, updated_at = ? WHERE id = ?", (new_status, utcnow().isoformat(), order_id))
            if new_status == "served" and row["order_type"] == "room" and row["stay_id"]:
                items = conn.execute("SELECT quantity, item_name FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
                desc = ", ".join(f"{i['quantity']}x {i['item_name']}" for i in items)
                exists = conn.execute("SELECT 1 FROM ledger_entries WHERE order_id = ?", (order_id,)).fetchone()
                if not exists:
                    conn.execute(
                        "INSERT INTO ledger_entries (id, stay_id, entry_type, description, amount, order_id, created_by) VALUES (?, ?, 'food', ?, ?, ?, ?)",
                        (f"ledger_{uuid.uuid4().hex}", row["stay_id"], f"Order: {desc}", row["total"], order_id, created_by),
                    )
        return OrderRepository.get_by_id(order_id)
