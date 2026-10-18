"""Billing service — business logic for ledger and payments.

Handles:
- Generate bill for a stay
- Record payment
- Calculate balance
"""
from api.utils.time import utcnow

from api.repositories.ledger import LedgerRepository
from api.repositories.orders import OrderRepository


class BillingService:
    @staticmethod
    def get_bill(stay_id: str) -> dict:
        """Get complete bill for a stay: entries, balance, orders."""
        entries = LedgerRepository.get_by_stay(stay_id)
        balance = LedgerRepository.get_balance(stay_id)
        orders = OrderRepository.get_by_stay(stay_id)

        charges = [e for e in entries if e["amount"] > 0]
        payments = [e for e in entries if e["amount"] < 0]

        total_charges = sum(e["amount"] for e in charges)
        total_payments = sum(abs(e["amount"]) for e in payments)

        return {
            "stay_id": stay_id,
            "entries": entries,
            "orders": orders,
            "charges": charges,
            "payments": payments,
            "total_charges": total_charges,
            "total_payments": total_payments,
            "balance": balance,
        }

    @staticmethod
    def record_payment(stay_id: str, amount: float, method: str = "cash",
                       upi_txn_id: str = None, receipt_ref: str = None,
                       collected_by: str = None, idempotency_key: str = None) -> dict:
        """Atomically record a valid payment in both the payment table and ledger."""
        import uuid
        from api.db import get_db
        from datetime import datetime
        import math

        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("Payment amount must be greater than zero")
        if method not in {"cash", "upi", "card"}:
            raise ValueError("Unsupported payment method")
        if not idempotency_key:
            idempotency_key = uuid.uuid4().hex
        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute(
                "SELECT * FROM payments WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if prior:
                row = dict(prior)
                same_txn = (row["upi_txn_id"] or "") == (upi_txn_id or "")
                same_receipt = (row["receipt_ref"] or "") == (receipt_ref or "")
                if (row["stay_id"] != stay_id or row["method"] != method or
                        abs(row["amount"] - amount) > 0.001 or not same_txn or not same_receipt):
                    raise ValueError("Idempotency key was already used for a different payment")
                balance = conn.execute(
                    "SELECT COALESCE(SUM(amount), 0) FROM ledger_entries WHERE stay_id = ?", (stay_id,)
                ).fetchone()[0]
                return {"payment_id": row["id"], "amount": row["amount"], "method": row["method"], "new_balance": balance}

            stay = conn.execute("SELECT status FROM stays WHERE id = ?", (stay_id,)).fetchone()
            if not stay:
                raise ValueError("Stay not found")
            if stay["status"] != "active":
                raise ValueError("Cannot record payment for a closed stay")
            if upi_txn_id:
                previous_txn = conn.execute(
                    "SELECT stay_id FROM payments WHERE upi_txn_id = ?", (upi_txn_id.strip(),)
                ).fetchone()
                if previous_txn:
                    raise ValueError("This UPI transaction has already been recorded")
            balance = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM ledger_entries WHERE stay_id = ?", (stay_id,)
            ).fetchone()[0]
            if amount - balance > 0.001:
                raise ValueError("Payment cannot exceed the outstanding balance")

            payment_id = f"pay_{uuid.uuid4().hex}"
            conn.execute(
                "INSERT INTO payments (id, stay_id, amount, method, upi_txn_id, receipt_ref, collected_by, idempotency_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (payment_id, stay_id, amount, method, upi_txn_id.strip() if upi_txn_id else None, receipt_ref, collected_by, idempotency_key),
            )
            conn.execute(
                "INSERT INTO ledger_entries (id, stay_id, entry_type, description, amount, payment_id, created_by, created_at) VALUES (?, ?, 'payment', ?, ?, ?, ?, ?)",
                (f"ledger_{uuid.uuid4().hex}", stay_id, f"Payment via {method}", -amount, payment_id, collected_by, utcnow().isoformat()),
            )
            new_balance = balance - amount

        return {
            "payment_id": payment_id,
            "amount": amount,
            "method": method,
            "new_balance": new_balance,
        }
