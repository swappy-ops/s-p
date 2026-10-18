"""Security and data-integrity regressions against the disposable pytest DB."""

from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from api.db import get_db, init_db
from api.main import app
from api.repositories.staff import StaffRepository


STAFF_ID = "TEST-STAFF"
STAFF_PIN = "test-pin-8347"


def seed_base():
    init_db()
    with get_db() as conn:
        conn.execute("INSERT OR IGNORE INTO rooms (id,name,type,base_price,capacity) VALUES ('R01','Test Private','private',1000,2)")
        conn.execute("INSERT OR IGNORE INTO rooms (id,name,type,base_price,capacity) VALUES ('R02','Test Private 2','private',1000,2)")
        conn.execute("INSERT OR IGNORE INTO rooms (id,name,type,base_price,capacity) VALUES ('D01','Test Dorm','dorm',500,2)")
        conn.execute("INSERT OR IGNORE INTO beds (id,room_id,label) VALUES ('D01-A','D01','Bed A')")
        conn.execute("INSERT OR IGNORE INTO beds (id,room_id,label) VALUES ('D01-B','D01','Bed B')")
        conn.execute("INSERT OR IGNORE INTO menu_items (id,name,category,price,prep_time_min) VALUES ('M-TEST','Test chai','beverages',50,5)")
        conn.execute("INSERT OR IGNORE INTO menu_items (id,name,category,price,is_available) VALUES ('M-OFF','Unavailable','beverages',99,0)")
        conn.execute("INSERT OR IGNORE INTO staff (id,name,role) VALUES (?, 'Test operator', 'kitchen')", (STAFF_ID,))
    StaffRepository.set_pin(STAFF_ID, STAFF_PIN)


@contextmanager
def staff_client():
    seed_base()
    with TestClient(app) as client:
        response = client.post("/api/staff/login", json={"staff_id": STAFF_ID, "pin": STAFF_PIN})
        assert response.status_code == 200, response.text
        auth = response.json()
        assert "pin" not in auth and "pin_hash" not in auth
        client.headers["Authorization"] = f"Bearer {auth['access_token']}"
        yield client


def checkin(client, name, phone, room="R01", bed=None):
    response = client.post("/api/checkin", json={
        "guest_name": name,
        "guest_phone": phone,
        "room_id": room,
        "bed_id": bed,
        "staff_name": "untrusted client value",
    })
    return response


def test_init_db_is_safe_to_repeat():
    init_db()
    init_db()
    with get_db() as conn:
        assert conn.execute("PRAGMA table_info(staff)").fetchall()
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(stays)")}
        assert {"booking_number", "expected_checkout"} <= cols


def test_init_db_adds_missing_columns_to_a_legacy_schema(tmp_path, monkeypatch):
    import api.db as db_module
    schema=Path(__file__).resolve().parents[1]/"api"/"schema.sql"
    old=schema.read_text(encoding="utf-8")
    old=old.replace("    booking_number  INTEGER UNIQUE,\n    expected_checkout TEXT,\n", "")
    old=old.replace("    idempotency_key TEXT UNIQUE,\n    request_hash    TEXT,\n", "")
    old=old.replace("    payment_id      TEXT,\n", "")
    old=old.replace("    pin_hash        TEXT,                    -- PBKDF2-SHA256 hash for newly provisioned PINs\n", "")
    old=old.replace("    collected_at    TEXT DEFAULT (datetime('now')),\n    idempotency_key TEXT UNIQUE\n", "    collected_at    TEXT DEFAULT (datetime('now'))\n")
    legacy_schema=tmp_path/"legacy_schema.sql"
    legacy_schema.write_text(old,encoding="utf-8")
    monkeypatch.setattr(db_module,"DB_PATH",str(tmp_path/"legacy.db"))
    db_module.init_db(str(legacy_schema))
    db_module.init_db(str(legacy_schema))
    with db_module.get_db() as conn:
        expected={
            "stays":{"booking_number","expected_checkout"},
            "orders":{"idempotency_key","request_hash"},
            "ledger_entries":{"payment_id"},
            "payments":{"idempotency_key"},
            "staff":{"pin_hash","photo_url","whatsapp","display_order"},
        }
        for table,columns in expected.items():
            actual={row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            assert columns <= actual


def test_sensitive_routes_require_staff_and_pin_fields_are_not_returned():
    seed_base()
    with TestClient(app) as client:
        assert client.get("/api/dashboard").status_code == 401
        assert client.get("/api/staff/list").status_code == 401
        response = client.post("/api/staff/login", json={"staff_id": STAFF_ID, "pin": STAFF_PIN})
        assert response.status_code == 200
        assert "pin" not in response.text and "pin_hash" not in response.text
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        staff = client.get("/api/staff/list")
        assert staff.status_code == 200
        assert all("pin" not in member and "pin_hash" not in member for member in staff.json())


def test_legacy_pin_upgrades_to_hash_without_exposure():
    init_db()
    with get_db() as conn:
        conn.execute("INSERT OR REPLACE INTO staff (id,name,role,pin,pin_hash) VALUES ('LEGACY','Legacy operator','manager','2468',NULL)")
    with TestClient(app) as client:
        response = client.post("/api/staff/login", json={"staff_id":"LEGACY", "pin":"2468"})
        assert response.status_code == 200
        assert "2468" not in response.text
    with get_db() as conn:
        staff = conn.execute("SELECT pin,pin_hash FROM staff WHERE id='LEGACY'").fetchone()
        assert staff["pin"] is None
        assert staff["pin_hash"].startswith("pbkdf2_sha256$")


def test_staff_login_has_a_failed_attempt_limit():
    seed_base()
    with TestClient(app) as client:
        for _ in range(8):
            assert client.post("/api/staff/login",json={"staff_id":STAFF_ID,"pin":"wrong-pin"}).status_code==401
        limited=client.post("/api/staff/login",json={"staff_id":STAFF_ID,"pin":STAFF_PIN})
        assert limited.status_code==429
    from api.security import clear_staff_login_failures
    clear_staff_login_failures("testclient")


def test_guest_portal_token_cannot_act_on_another_stay():
    with staff_client() as client:
        first = checkin(client, "Test Guest One", "+15550000001", "R01").json()
        second = checkin(client, "Test Guest Two", "+15550000002", "R02").json()
        token = first["token"]
        crossed_order = client.post("/api/orders", json={
            "order_type":"room", "stay_id":second["stay"]["id"], "portal_token":token,
            "items":[{"menu_item_id":"M-TEST","quantity":1}], "idempotency_key":"cross-order-key-0001",
        })
        assert crossed_order.status_code == 403
        crossed_payment = client.post(f"/api/portal/{token}/payment", json={
            "stay_id":second["stay"]["id"], "method":"pay_later", "amount":999999,
        })
        assert crossed_payment.status_code == 403
        with get_db() as conn:
            assert conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM service_requests").fetchone()[0] == 0


def test_order_validation_and_serving_are_atomic_and_idempotent():
    with staff_client() as client:
        stay = checkin(client, "Order guest", "+15550000003", "R01").json()
        token = stay["token"]
        for items in ([], [{"menu_item_id":"UNKNOWN","quantity":1}], [{"menu_item_id":"M-TEST","quantity":0}], [{"menu_item_id":"M-TEST","quantity":-1}]):
            response = client.post("/api/orders", json={"order_type":"room","stay_id":stay["stay"]["id"],"portal_token":token,"items":items,"idempotency_key":"invalid-order-key-0001"})
            assert response.status_code == 400
        with get_db() as conn:
            assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
        request={"order_type":"room","stay_id":stay["stay"]["id"],"portal_token":token,"items":[{"menu_item_id":"M-TEST","quantity":2}],"idempotency_key":"valid-order-key-000001"}
        order = client.post("/api/orders", json=request)
        assert order.status_code == 200, order.text
        order_id = order.json()["id"]
        retry=client.post("/api/orders",json=request)
        assert retry.status_code==200 and retry.json()["id"]==order_id
        conflict_key=client.post("/api/orders",json={**request,"items":[{"menu_item_id":"M-TEST","quantity":1}]})
        assert conflict_key.status_code==400
        with get_db() as conn:
            assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]==1
        for _ in range(2):
            served = client.post(f"/api/orders/{order_id}/status", json={"status":"served"})
            assert served.status_code == 200
        with get_db() as conn:
            assert conn.execute("SELECT COUNT(*) FROM ledger_entries WHERE order_id=?",(order_id,)).fetchone()[0] == 1


def test_payment_amount_ledger_atomicity_and_idempotency():
    with staff_client() as client:
        stay = checkin(client, "Payment guest", "+15550000004", "R01").json()
        stay_id = stay["stay"]["id"]
        with get_db() as conn:
            conn.execute("INSERT INTO ledger_entries (id,stay_id,entry_type,description,amount) VALUES ('charge-1',?,'misc','Test charge',100)",(stay_id,))
        payload={"stay_id":stay_id,"amount":100,"method":"cash","idempotency_key":"payment-test-key-00001"}
        first=client.post("/api/payment",json=payload)
        assert first.status_code==200,first.text
        again=client.post("/api/payment",json=payload)
        assert again.status_code==200 and again.json()["payment_id"]==first.json()["payment_id"]
        too_much=client.post("/api/payment",json={**payload,"amount":101,"idempotency_key":"payment-test-key-00002"})
        assert too_much.status_code==400
        with get_db() as conn:
            assert conn.execute("SELECT COUNT(*) FROM payments WHERE stay_id=?",(stay_id,)).fetchone()[0]==1
            assert conn.execute("SELECT COUNT(*) FROM ledger_entries WHERE payment_id=?",(first.json()["payment_id"],)).fetchone()[0]==1
            assert conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger_entries WHERE stay_id=?",(stay_id,)).fetchone()[0]==0


def test_same_upi_transaction_cannot_be_recorded_twice():
    with staff_client() as client:
        stay=checkin(client,"UPI test guest","+15550000012","R01").json()
        stay_id=stay["stay"]["id"]
        with get_db() as conn:
            conn.execute("INSERT INTO ledger_entries (id,stay_id,entry_type,description,amount) VALUES ('upi-charge',?,'misc','Test charge',100)",(stay_id,))
        payload={"stay_id":stay_id,"amount":50,"method":"upi","upi_txn_id":"TEST-UPI-UNIQUE-1","idempotency_key":"upi-key-000000000001"}
        assert client.post("/api/payment",json=payload).status_code==200
        duplicate={**payload,"idempotency_key":"upi-key-000000000002"}
        response=client.post("/api/payment",json=duplicate)
        assert response.status_code==400


def test_checkout_is_repeatable_and_room_allocation_is_exclusive():
    with staff_client() as client:
        first=checkin(client,"Room guest one","+15550000005","R01")
        assert first.status_code==200
        conflict=checkin(client,"Room guest two","+15550000006","R01")
        assert conflict.status_code==409
        stay_id=first.json()["stay"]["id"]
        one=client.post("/api/checkout",json={"stay_id":stay_id,"staff_name":"ignored"})
        two=client.post("/api/checkout",json={"stay_id":stay_id,"staff_name":"ignored"})
        assert one.status_code==200 and two.status_code==200
        assert one.json()["stay"]["status"]==two.json()["stay"]["status"]=="checked_out"
        with get_db() as conn:
            assert conn.execute("SELECT COUNT(*) FROM ledger_entries WHERE stay_id=? AND entry_type='room'",(stay_id,)).fetchone()[0]==1
        no_bed=checkin(client,"Dorm guest one","+15550000007","D01")
        assert no_bed.status_code==409
        bed_a=checkin(client,"Dorm guest two","+15550000008","D01","D01-A")
        bed_a_again=checkin(client,"Dorm guest three","+15550000009","D01","D01-A")
        bed_b=checkin(client,"Dorm guest four","+15550000010","D01","D01-B")
        assert bed_a.status_code==200 and bed_a_again.status_code==409 and bed_b.status_code==200
        assert bed_a.json()["stay"]["booking_number"] != bed_b.json()["stay"]["booking_number"]
        occupancy=client.get("/api/dashboard/occupancy").json()["property"]
        assert occupancy["occupied_private_rooms"]==0
        assert occupancy["occupied_units"]==2
        assert occupancy["total_units"]==4


def test_inventory_never_goes_negative_and_menu_is_canonical():
    with staff_client() as client:
        with get_db() as conn:
            conn.execute("INSERT INTO inventory_categories (id,name) VALUES ('test-cat','Test')")
            conn.execute("INSERT INTO inventory_items (id,category_id,name,unit,current_stock,threshold) VALUES ('test-item','test-cat','Stock test','pcs',2,1)")
        over=client.post("/api/inventory/consume",json={"item_id":"test-item","quantity":3})
        assert over.status_code==400
        okay=client.post("/api/inventory/consume",json={"item_id":"test-item","quantity":2})
        assert okay.status_code==200
        menu=client.get("/api/menu").json()
        ids={item["id"] for group in menu.values() for item in group}
        assert "M-TEST" in ids and "M-OFF" not in ids
        assert client.get("/api/perool/categories").status_code == 200
        assert client.get("/api/perool/products").status_code == 200
