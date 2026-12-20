# Stars & Pines V2

Local-first hospitality operations system for **Stars & Pines, Kasar Devi** — a guesthouse and café in the Kumaon Himalaya.

One Python backend, one SQLite file, five single-file web apps. No cloud between check-in and bill.

```
┌──────────────────────────────────────────────────┐
│                 FastAPI Backend                   │
│      SQLite (sp_v2.db) — raw SQL, no ORM          │
│                                                   │
│   /api/checkin  /api/orders   /api/kitchen/queue  │
│   /api/bill/*   /api/inventory /api/dashboard     │
│   /api/portal/{token}/*  /api/menu  /api/rooms    │
└────────┬──────────┬──────────┬──────────┬────────┘
         │          │          │          │
   ┌─────▼────┐ ┌───▼────┐ ┌───▼─────┐ ┌──▼───────┐
   │ GUEST    │ │ GUEST  │ │ FAMILY  │ │ CAFE     │
   │ ENTRY    │ │ PORTAL │ │ APP     │ │ APP      │
   │          │ │        │ │         │ │          │
   │ Check-in │ │ Orders │ │ Kitchen │ │ Table    │
   │ Rooms    │ │ Bill   │ │ House-  │ │ ordering │
   │ Tokens   │ │ Cleaning│ │ keeping │ │ by QR/   │
   │ & QR     │ │ Guide  │ │ Checkout│ │ table    │
   └──────────┘ │ Perool │ │ Billing │ └──────────┘
                │ Store  │ │ Logs    │
                └────────┘ └─────────┘
```

## The apps

| App | Path | Who uses it | What it does |
|---|---|---|---|
| **Guest Entry** | `/guest-entry/` | Front desk | Check guests in, assign room or dorm bed, generate the guest's portal token, share it as a QR code, check out and settle the bill |
| **Guest Portal** | `/guest-portal/` | Guests, via QR link | Room info, food ordering, bill view, cleaning request, complaints, concierge requests, places guide, Perool store |
| **Family App** | `/family-app/` | Owners & staff | Single-screen operations hub: live dashboard, arrivals/departures, kitchen queue, guest-request queue (complaints, cleaning, concierge), checkout & billing, inventory with menu sold-out toggles, logs |
| **Cafe App** | `/cafe/?table=Table 3` | Café tables | Walk-in table ordering; orders flow straight into the same kitchen queue |
| **Operations Board** | `/dashboard/` | Front desk / on duty | Full-screen live board (staff sign-in): occupancy, takings, kitchen, guest-request queue, arrivals/departures, rooms, low stock. Polls the API every 20 s |

All frontend apps are single-file HTML (no build step, no framework install) talking to the API via [`shared/api.js`](shared/api.js), with staff routes authenticated by a bearer token issued at `/api/staff/login`.

## Tech stack

- **Backend** — Python 3.10+, FastAPI, Uvicorn, Pydantic v2
- **Database** — SQLite, raw SQL prepared statements (`api/schema.sql`), no ORM
- **Auth** — staff login with PBKDF2-hashed PINs, login-rate limiting, per-request staff identity
- **Guest access** — one-time portal tokens (no guest accounts, no passwords)
- **Tests** — pytest endpoint & security-integrity suite (`tests/`)

## Quick start

### Windows

```bat
setup.bat
start.bat
```

### Linux / macOS

```bash
bash setup.sh
bash start.sh
```

`setup` creates a virtualenv, installs dependencies, and initializes `sp_v2.db`. `start` runs Uvicorn on `0.0.0.0:8000` with reload.

Then open:

```
Guest Entry   http://localhost:8000/guest-entry/
Guest Portal  http://localhost:8000/guest-portal/
Family App    http://localhost:8000/family-app/
Cafe App      http://localhost:8000/cafe/?table=Table%201
API docs      http://localhost:8000/docs
```

### Manual setup

```bash
pip install -r requirements.txt
python scripts/init_db.py        # create database
python scripts/seed.py           # optional sample data
python scripts/set_staff_pin.py  # provision a staff PIN (repeat per staff account)
uvicorn api.main:app --reload --port 8000
```

## Configuration

Copy [`.env.example`](.env.example) to `.env`:

| Variable | Purpose |
|---|---|
| `SP_DB_PATH` | SQLite file location (default `./sp_v2.db`) |
| `SP_TOKEN_SECRET` | Long random string — keeps staff sessions valid across server restarts. Ephemeral if blank |
| `SP_CORS_ORIGINS` | Optional exact origins, only for a separately-hosted frontend |
| `SP_BACKUP_DIR` / `SP_BACKUP_SCHEDULE` | Backup target and nightly time |
| `SP_WHATSAPP_NUMBER` / `SP_WHATSAPP_API_KEY` | WhatsApp notifications (planned phase) |

Security notes:

- Seeded staff accounts have **no default PIN**; PINs are hashed (PBKDF2) and provisioned interactively, and the staff API never returns PIN material.
- A guest portal token only grants access to the stay it was issued for; the portal cannot itself assert that an outside payment succeeded (payment requests become a "settle with staff" concierge task).
- Ledger entries are append-only; deletes elsewhere are soft deletes.

## Data model (core tables)

| Table | Contents |
|---|---|
| `guests` | Guest master record (name/phone/ID) |
| `rooms`, `beds` | Private rooms and dorm berths |
| `stays` | Check-in/out, status, booking number, charges |
| `menu_items` | Café menu |
| `orders`, `order_items` | Room and café orders; idempotency keys on order creation |
| `ledger_entries` | Append-only billing (room nights, F&B, payments) |
| `staff` | Staff accounts, PBKDF2 PINs |
| `cleaning_requests` | Housekeeping queue |
| `guest_portal_tokens` | QR access tokens |
| `grievances`, `service_requests`, `notifications` | Guest concerns, experiences/concierge tasks, notices |
| `places`, `perool_*` | Places guide and Perool store catalogue |

## Design principles

1. **Local-first** — Kasar Devi network is unreliable; everything runs on one machine against an on-disk SQLite file.
2. **Single file** — one `.db`, backed up nightly (`scripts/backup.py`, scheduled at 02:00).
3. **No ORM** — raw SQL in thin repositories; services hold business logic; routes stay boring.
4. **Append-only billing** — the ledger is never rewritten.
5. **Timestamps in UTC** — the frontend converts to IST for display.

## Directory structure

```
starsandpinesv2/
├── api/                      # FastAPI backend
│   ├── main.py               # App entry, static app mounting
│   ├── db.py                 # SQLite connection helpers
│   ├── schema.sql            # Full DDL
│   ├── security.py           # Token issuing, login limiting
│   ├── repositories/         # SQL query layer (thin)
│   ├── services/             # Business logic
│   └── routes/               # HTTP endpoints
├── guest-entry/              # Front-desk check-in app
├── guest-portal/             # Guest-facing portal app
├── family-app/               # Operations dashboard app
├── cafe-app/                 # Café table ordering app
├── shared/api.js             # Shared fetch/API client used by all apps
├── stars-and-pines-dashboard.html  # Standalone offline dashboard
├── scripts/                  # init_db, seed, backup, set_staff_pin
├── assets/                   # Media storage (menu photos, scans, art)
├── backups/                  # Nightly DB copies
├── provision/                # systemd units, nginx config, Firefox kiosk, launchers
├── tests/                    # pytest suite (endpoints + security integrity)
├── docs/                     # Design system, audits, release reports, previews
├── archive/                  # Archived Firebase version (read-only reference)
├── setup.bat / setup.sh      # One-command environment setup
└── start.bat / start.sh      # Run the server
```

## Deployment

The `provision/` directory holds everything needed for the guesthouse machine: systemd services (`starsandpines-web`, nightly backup timer), an nginx site config, Firefox kiosk setup, and desktop launchers per app. See [`provision/README.md`](provision/README.md).

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The suite covers API behavior end-to-end and a security-integrity pass (auth, token scoping, idempotency, ledger immutability).

## Migration from Firebase

The original Firebase version lives in [`archive/firebase-version/`](archive/firebase-version/) as a read-only reference and fallback. V2 supersedes it once stable.

## License

Private — © Stars & Pines, Kasar Devi.
