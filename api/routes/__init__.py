"""Stars & Pines V2 — API Routes.

Thin routes. All business logic in services.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from typing import Literal, Optional
from datetime import date

from api.services.guest_service import GuestService
from api.services.stay_service import StayService
from api.services.billing_service import BillingService
from api.services.kitchen_service import KitchenService
from api.services.occupancy_service import OccupancyService
from api.services.inventory_service import InventoryService
from api.services.dashboard_service import DashboardService
from api.services.orders import OrderService
from api.repositories.menu import MenuRepository
from api.repositories.guests import GuestRepository
from api.repositories.grievances import GrievanceRepository
from api.repositories.notifications import NotificationRepository
from api.repositories.requests import ServiceRequestRepository
from api.repositories.tokens import TokenRepository
from api.repositories.staff import StaffRepository
from api.repositories.orders import OrderRepository
from api.repositories.cleaning import CleaningRepository
from api.repositories.rooms import RoomRepository, BedRepository

router = APIRouter(prefix="/api")


# ─── Pydantic Models ───

class CheckInRequest(BaseModel):
    guest_name: str
    guest_phone: str
    guest_email: Optional[str] = None
    id_type: Optional[str] = None
    id_number: Optional[str] = None
    nationality: str = "Indian"
    room_id: str
    bed_id: Optional[str] = None
    expected_checkout: Optional[date] = None
    notes: Optional[str] = None
    staff_name: str

    @field_validator("expected_checkout")
    @classmethod
    def checkout_must_be_future(cls, value):
        if value and value <= date.today():
            raise ValueError("Expected checkout must be after today")
        return value


class CheckoutRequest(BaseModel):
    stay_id: str
    staff_name: str


class OrderRequest(BaseModel):
    order_type: str  # 'room' | 'cafe'
    stay_id: Optional[str] = None
    guest_id: Optional[str] = None
    table_label: Optional[str] = None
    notes: Optional[str] = None
    items: list[dict]  # [{menu_item_id, quantity, notes}]
    portal_token: Optional[str] = None
    idempotency_key: str = Field(min_length=16, max_length=100)


class OrderStatusRequest(BaseModel):
    status: str  # 'preparing' | 'served' | 'cancelled'
    staff_name: Optional[str] = None


class PaymentRequest(BaseModel):
    stay_id: str
    amount: float = Field(gt=0, le=10000000)
    method: Literal["cash", "upi", "card"] = "cash"
    upi_txn_id: Optional[str] = None
    receipt_ref: Optional[str] = None
    collected_by: Optional[str] = None
    idempotency_key: str = Field(min_length=16, max_length=100)


class StaffLoginRequest(BaseModel):
    staff_id: str
    pin: str


class CleaningRequest(BaseModel):
    stay_id: str
    room_id: str
    notes: Optional[str] = None


class RestockRequest(BaseModel):
    item_id: str
    quantity: float
    note: Optional[str] = None
    logged_by: Optional[str] = None


class ConsumeRequest(BaseModel):
    item_id: str
    quantity: float
    note: Optional[str] = None
    logged_by: Optional[str] = None


class GrievanceRequest(BaseModel):
    stay_id: Optional[str] = None
    type: str
    message: str
    severity: str = "medium"


class ServiceRequestCreate(BaseModel):
    stay_id: Optional[str] = None
    request_type: str  # 'experience' | 'concierge'
    type: str
    notes: Optional[str] = None


class PortalPaymentRequest(BaseModel):
    stay_id: Optional[str] = None  # accepted for old clients; never trusted for identity
    amount: Optional[float] = Field(default=None, gt=0, le=10000000)
    method: Literal["cash", "upi", "card", "pay_later"] = "pay_later"
    notes: Optional[str] = None


class PortalCleaningRequest(BaseModel):
    notes: Optional[str] = None


def _portal_stay(token: str, requested_stay_id: str | None = None) -> dict:
    token_data = TokenRepository.validate(token)
    if not token_data:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if requested_stay_id and requested_stay_id != token_data["stay_id"]:
        raise HTTPException(status_code=403, detail="Token does not grant access to that stay")
    return token_data


# ─── Staff Auth ───

@router.post("/staff/login")
def staff_login(req: StaffLoginRequest, request: Request):
    from api.security import staff_login_limited, record_staff_login_failure, clear_staff_login_failures
    client_key = request.client.host if request.client else "unknown"
    if staff_login_limited(client_key):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Try again later.")
    staff = StaffRepository.authenticate(req.staff_id, req.pin)
    if not staff:
        record_staff_login_failure(client_key)
        raise HTTPException(status_code=401, detail="Invalid staff ID or PIN")
    clear_staff_login_failures(client_key)
    from api.security import issue_staff_token
    return {"staff": staff, "access_token": issue_staff_token(staff), "token_type": "bearer", "expires_in": 28800}


@router.get("/staff/list")
def list_staff():
    return StaffRepository.list_all()


# ─── Guest Entry (Check-in / Checkout) ───

@router.post("/checkin")
def checkin(req: CheckInRequest, request: Request):
    """Check in a guest: creates guest (if new), stay, and token."""
    # Find or create guest
    guest = GuestService.find_or_create(
        name=req.guest_name,
        phone=req.guest_phone,
        email=req.guest_email,
        id_type=req.id_type,
        id_number=req.id_number,
        nationality=req.nationality,
    )

    # Create stay + token
    try:
        stay = StayService.checkin(
            guest_id=guest["id"], room_id=req.room_id, staff_name=request.state.staff_name,
            notes=req.notes, bed_id=req.bed_id,
            expected_checkout=req.expected_checkout.isoformat() if req.expected_checkout else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    return {
        "guest": guest,
        "stay": stay,
        "token": stay.get("token"),
        "portal_url": f"/guest-portal?token={stay.get('token')}",
    }


@router.get("/next-booking-number")
def next_booking_number():
    """Return the next sequential booking number (1, 2, 3, ...)."""
    from api.db import get_db
    with get_db() as conn:
        row = conn.execute("SELECT COALESCE(MAX(booking_number), 0) as current FROM stays").fetchone()
        return {"booking_number": row["current"] + 1}


@router.post("/checkout")
def checkout(req: CheckoutRequest, request: Request):
    """Check out a guest: computes charges, closes stay, deactivates token."""
    try:
        stay = StayService.checkout(req.stay_id, request.state.staff_name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    if not stay:
        raise HTTPException(status_code=404, detail="Stay not found")

    bill = BillingService.get_bill(req.stay_id)
    return {"stay": stay, "bill": bill}


@router.get("/guests/search")
def search_guests(q: str):
    return GuestService.search(q)


@router.get("/guests/{guest_id}")
def get_guest(guest_id: str):
    guest = GuestService.get_guest_history(guest_id)
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")
    return guest


# ─── Guest Portal ───

@router.get("/portal/validate")
def validate_token(token: str):
    """Validate a guest portal token. Returns stay info if valid."""
    result = TokenRepository.validate(token)
    if not result:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return result


@router.get("/portal/{token}/bill")
def get_portal_bill(token: str):
    """Get bill for a guest portal token."""
    token_data = TokenRepository.validate(token)
    if not token_data:
        raise HTTPException(status_code=401, detail="Invalid token")
    return BillingService.get_bill(token_data["stay_id"])


@router.get("/portal/{token}/orders")
def get_portal_orders(token: str):
    """Get orders for a guest portal token."""
    from api.repositories.orders import OrderRepository
    token_data = TokenRepository.validate(token)
    if not token_data:
        raise HTTPException(status_code=401, detail="Invalid token")
    return OrderRepository.get_by_stay(token_data["stay_id"])


@router.get("/portal/{token}/grievances")
def get_portal_grievances(token: str):
    return GrievanceRepository.get_by_stay(_portal_stay(token)["stay_id"])


@router.get("/portal/{token}/service-requests")
def get_portal_service_requests(token: str, request_type: Optional[str] = None):
    return ServiceRequestRepository.get_by_stay(_portal_stay(token)["stay_id"], request_type)


@router.get("/portal/{token}/notifications")
def get_portal_notifications(token: str):
    stay_id = _portal_stay(token)["stay_id"]
    return NotificationRepository.get_by_stay(stay_id) + NotificationRepository.get_broadcasts()


@router.post("/portal/{token}/cleaning")
def create_portal_cleaning(token: str, req: PortalCleaningRequest):
    import uuid
    from datetime import datetime
    data = _portal_stay(token)
    request_id = f"clean_{uuid.uuid4().hex}"
    return CleaningRepository.create(request_id, data["stay_id"], data["room_id"], req.notes)


@router.post("/portal/{token}/grievances")
def create_portal_grievance(token: str, req: GrievanceRequest):
    import uuid
    from datetime import datetime
    data = _portal_stay(token, req.stay_id)
    gid = f"griev_{uuid.uuid4().hex}"
    grievance = GrievanceRepository.create(gid, data["stay_id"], req.type, req.message, req.severity)
    NotificationRepository.create(
        f"notif_{uuid.uuid4().hex}", stay_id=data["stay_id"],
        message=f"Guest concern: {req.type} — {req.message[:50]}", ntype="grievance",
        priority="high" if req.severity in ("high", "urgent") else "normal",
    )
    return grievance


@router.post("/portal/{token}/service-requests")
def create_portal_service_request(token: str, req: ServiceRequestCreate):
    import uuid
    data = _portal_stay(token, req.stay_id)
    return ServiceRequestRepository.create(
        f"sr_{uuid.uuid4().hex}", data["stay_id"], req.request_type, req.type, req.notes
    )


# ─── Menu ───

@router.get("/menu")
def get_menu():
    return MenuRepository.get_by_category()


@router.get("/menu/available")
def get_available_menu():
    return MenuRepository.get_available()


@router.post("/menu/{item_id}/toggle")
def toggle_menu_item(item_id: str, is_available: bool = True):
    if not MenuRepository.get_by_id(item_id):
        raise HTTPException(status_code=404, detail="Menu item not found")
    MenuRepository.toggle_availability(item_id, is_available)
    return {"item_id": item_id, "is_available": is_available}


# ─── Orders ───

@router.post("/orders")
def create_order(req: OrderRequest):
    if req.order_type == "room":
        if not req.portal_token:
            raise HTTPException(status_code=401, detail="Guest portal token required for room orders")
        token_data = _portal_stay(req.portal_token, req.stay_id)
        stay_id = token_data["stay_id"]
    else:
        stay_id = None
        if req.order_type != "cafe":
            raise HTTPException(status_code=400, detail="Invalid order type")
        if req.table_label and (len(req.table_label) > 50 or any(ord(c) < 32 for c in req.table_label)):
            raise HTTPException(status_code=400, detail="Invalid table label")
    try:
        return OrderService.create_order(
            order_type=req.order_type, stay_id=stay_id, guest_id=req.guest_id,
            table_label=req.table_label, notes=req.notes, items=req.items,
            idempotency_key=req.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/orders/{order_id}/status")
def update_order_status(order_id: str, req: OrderStatusRequest, request: Request):
    try:
        result = OrderService.update_status(order_id, req.status, request.state.staff_name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    if not result:
        raise HTTPException(status_code=404, detail="Order not found")
    return result


# ─── Kitchen Queue ───

@router.get("/kitchen/queue")
def get_kitchen_queue():
    return KitchenService.get_queue()


@router.get("/kitchen/stats")
def get_kitchen_stats():
    return KitchenService.get_today_stats()


# ─── Dashboard / Occupancy ───

@router.get("/dashboard")
def get_full_dashboard():
    """Single endpoint: everything the Family App needs."""
    return DashboardService.get_full_dashboard()


@router.get("/dashboard/occupancy")
def get_occupancy():
    return OccupancyService.current_occupancy()


@router.get("/dashboard/arrivals")
def get_arrivals():
    return OccupancyService.arrivals_today()


@router.get("/dashboard/departures")
def get_departures():
    return OccupancyService.departures_today()


@router.get("/dashboard/revenue")
def get_revenue():
    return OccupancyService.revenue_today()


# ─── Rooms & Beds ───

@router.get("/rooms")
def get_rooms():
    return RoomRepository.list_all()


@router.get("/rooms/available")
def get_available_rooms():
    return RoomRepository.get_available_rooms()


@router.get("/rooms/{room_id}/beds")
def get_room_beds(room_id: str):
    return BedRepository.list_by_room(room_id)


@router.get("/beds/available")
def get_available_beds():
    return BedRepository.get_available_beds()


# ─── Billing ───

@router.get("/bill/{stay_id}")
def get_bill(stay_id: str):
    return BillingService.get_bill(stay_id)


@router.post("/payment")
def record_payment(req: PaymentRequest, request: Request):
    try:
        return BillingService.record_payment(
            stay_id=req.stay_id, amount=req.amount, method=req.method,
            upi_txn_id=req.upi_txn_id, receipt_ref=req.receipt_ref,
            collected_by=request.state.staff_name, idempotency_key=req.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ─── Cleaning Requests ───

@router.post("/cleaning")
def create_cleaning_request(req: CleaningRequest):
    import uuid
    from datetime import datetime
    request_id = f"clean_{uuid.uuid4().hex}"
    return CleaningRepository.create(request_id, req.stay_id, req.room_id, req.notes)


@router.get("/cleaning/pending")
def get_pending_cleaning():
    return CleaningRepository.get_pending()


@router.get("/cleaning/stay/{stay_id}")
def get_cleaning_by_stay(stay_id: str):
    return CleaningRepository.get_by_stay(stay_id)


@router.post("/cleaning/{request_id}/status")
def update_cleaning_status(request_id: str, status: str):
    result = CleaningRepository.update_status(request_id, status)
    if not result:
        raise HTTPException(status_code=404, detail="Cleaning request not found")
    return result


# ─── Inventory ───

@router.get("/inventory")
def get_inventory():
    return InventoryService.get_full_inventory()


@router.post("/inventory/restock")
def restock_item(req: RestockRequest, request: Request):
    try:
        result = InventoryService.restock(req.item_id, req.quantity, req.note, request.state.staff_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not result:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    return result


@router.post("/inventory/consume")
def consume_item(req: ConsumeRequest, request: Request):
    try:
        result = InventoryService.consume(req.item_id, req.quantity, req.note, request.state.staff_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not result:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    return result


# ─── Grievances ───

@router.post("/grievances")
def create_grievance(req: GrievanceRequest):
    import uuid
    from datetime import datetime
    gid = f"griev_{uuid.uuid4().hex}"
    grievance = GrievanceRepository.create(gid, req.stay_id, req.type, req.message, req.severity)

    # Create notification for staff
    NotificationRepository.create(
        f"notif_{uuid.uuid4().hex}",
        stay_id=req.stay_id,
        message=f"Guest concern: {req.type} — {req.message[:50]}",
        ntype="grievance",
        priority="high" if req.severity in ("high", "urgent") else "normal",
    )
    return grievance


@router.get("/grievances")
def get_grievances(stay_id: Optional[str] = None, status: Optional[str] = None):
    if stay_id:
        return GrievanceRepository.get_by_stay(stay_id)
    return GrievanceRepository.get_all(status)


@router.post("/grievances/{grievance_id}/status")
def update_grievance_status(grievance_id: str, status: str, staff_name: Optional[str] = None):
    result = GrievanceRepository.update_status(grievance_id, status, staff_name)
    if not result:
        raise HTTPException(status_code=404, detail="Grievance not found")
    return result


# ─── Notifications ───

@router.get("/notifications")
def get_notifications(stay_id: str):
    stay_notifs = NotificationRepository.get_by_stay(stay_id)
    broadcasts = NotificationRepository.get_broadcasts()
    return stay_notifs + broadcasts


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str):
    result = NotificationRepository.mark_read(notification_id)
    if not result:
        raise HTTPException(status_code=404, detail="Notification not found")
    return result


@router.post("/notifications/read-all")
def mark_all_notifications_read(stay_id: str):
    count = NotificationRepository.mark_all_read(stay_id)
    return {"marked_read": count}


# ─── Service Requests (Experiences + Concierge) ───

@router.post("/service-requests")
def create_service_request(req: ServiceRequestCreate):
    import uuid
    from datetime import datetime
    rid = f"sr_{uuid.uuid4().hex}"
    return ServiceRequestRepository.create(rid, req.stay_id, req.request_type, req.type, req.notes)


@router.get("/service-requests")
def get_service_requests(stay_id: Optional[str] = None, request_type: Optional[str] = None, status: Optional[str] = None):
    if stay_id:
        return ServiceRequestRepository.get_by_stay(stay_id, request_type)
    rows = ServiceRequestRepository.get_all(status)
    if request_type:
        rows = [r for r in rows if r.get("request_type") == request_type]
    return rows


@router.post("/service-requests/{request_id}/status")
def update_service_request_status(request_id: str, status: str):
    result = ServiceRequestRepository.update_status(request_id, status)
    if not result:
        raise HTTPException(status_code=404, detail="Service request not found")
    return result


# ─── Portal Payment ───

@router.post("/portal/{token}/payment")
def portal_payment(token: str, req: PortalPaymentRequest):
    """A portal cannot assert that an external payment succeeded."""
    token_data = _portal_stay(token, req.stay_id)
    if req.method != "pay_later":
        raise HTTPException(status_code=400, detail="Online payment confirmation is not configured; settle with staff")
    import uuid
    from datetime import datetime
    rid = f"sr_{uuid.uuid4().hex}"
    request = ServiceRequestRepository.create(
        rid, token_data["stay_id"], "concierge", "payment_settlement", req.notes or "Guest requested to settle at checkout"
    )
    NotificationRepository.create(
        f"notif_{uuid.uuid4().hex}",
        stay_id=token_data["stay_id"],
        message="Guest requested to settle the bill with staff at checkout",
        ntype="payment",
        priority="normal",
    )
    return {"request_id": request["id"], "status": "requested", "message": "Please settle with staff; no payment has been recorded."}


@router.get("/cafe/orders/{order_id}")
def get_cafe_order(order_id: str):
    order = OrderRepository.get_by_id(order_id)
    if not order or order["order_type"] != "cafe":
        raise HTTPException(status_code=404, detail="Cafe order not found")
    return {"id": order["id"], "status": order["status"], "total": order["total"], "items": order["items"], "created_at": order["created_at"]}


# ─── Places Guide ───

@router.get("/places")
def get_places():
    """Get all active places/attractions for the guest portal."""
    from api.db import get_db
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM places WHERE is_active = 1 ORDER BY sort_order, name"
        ).fetchall()
    return [dict(r) for r in rows]


# ─── Perool Store ───

@router.get("/perool/categories")
def get_perool_categories():
    """Get all active Perool product categories."""
    from api.db import get_db
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM perool_categories WHERE is_active = 1 ORDER BY sort_order, name"
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/perool/products")
def get_perool_products(category_id: str = ""):
    """Get Perool products, optionally filtered by category."""
    from api.db import get_db
    with get_db() as conn:
        if category_id:
            rows = conn.execute(
                "SELECT * FROM perool_products WHERE category_id = ? AND is_available = 1 ORDER BY sort_order, name",
                (category_id,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM perool_products WHERE is_available = 1 ORDER BY category_id, sort_order, name"
            ).fetchall()
    return [dict(r) for r in rows]


# ─── Staff Contacts ───

@router.get("/staff/contacts")
def get_staff_contacts():
    """Get staff contacts for the guest portal (name, role, phone, whatsapp, photo)."""
    from api.db import get_db
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, name, role, phone, whatsapp, photo_url, display_order "
            "FROM staff WHERE is_active = 1 ORDER BY display_order, name"
        ).fetchall()
    return [dict(r) for r in rows]
