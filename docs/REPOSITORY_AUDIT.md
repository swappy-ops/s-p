# Repository Audit — Stars & Pines V2

**Audit date:** 2026-10-18  
**Repository:** `C:/Users/swapn/OneDrive/Desktop/starsandpinesv2-main`  
**Scope:** Guest Dashboard and Family App in `family-app/index.html`, Guest App in `guest-portal/index.html`, Cafe App in `cafe-app/index.html`, and the API/data work required to preserve those workflows.

## Baseline and boundaries

- `archive/firebase-version/` is the legacy public-site archive. All nine files in that directory are listed in [`PROTECTED_BASELINE.sha256`](PROTECTED_BASELINE.sha256). Final SHA-256 comparison: **9/9 unchanged**.
- The push target's clean GitHub `main` commit (`4d59930fddb57d0a190819f921baea05ccee687a`) had a distinct archive snapshot. It is separately protected by [`PROTECTED_BASELINE_GITHUB_MAIN.sha256`](PROTECTED_BASELINE_GITHUB_MAIN.sha256); after porting the implementation onto a feature branch, that target baseline also compares **9/9 unchanged**.
- The repository has no `.git` directory, so a VCS diff could not be used. Files changed are listed in [`TEST_AND_RELEASE_REPORT.md`](TEST_AND_RELEASE_REPORT.md).
- The root `stars-and-pines-dashboard.html` was inspected before editing. It is a separate legacy operations mockup, not the public marketing website and not mounted by `api/main.py`. Its pre-edit SHA-256 was `FFC31D3D97BC1403BD0C4E141230B57FFB77311E30944926C6982668DEA2F48F`. Only the two staff-name references required by the removal directive were replaced with generic labels; no layout, routes, or styling were redesigned.
- `assets/menu/` and `assets/scans/` contain only `.gitkeep`; no supplied menu scans or contact/place source files were present. UI surfaces now read menu, places, Perool, and published staff contacts from the existing API/database rather than presenting those unsupported details as verified facts.

## Verified defects and disposition

| Finding | Evidence before change | Disposition |
|---|---|---|
| Database initialization failed on second run | Reproduction: first `init_db()` succeeded; second failed with `OperationalError: duplicate column name: photo_url` | Added column-existence checks, additive compatibility migrations, and a stable backfill for booking numbers. Repeated init regression passes. |
| Staff PIN data exposure and no operation authorization | Staff list selected `*`; sensitive API routes had no authorization | PBKDF2-SHA256 PIN hashes, legacy-PIN upgrade on successful login, signed expiring HMAC bearer sessions, PIN-free API responses, login attempt limit, and middleware protection for staff operations. |
| Guest portal could target another stay | Portal payment accepted a body `stay_id` unrelated to the validated token | Guest reads/writes derive the stay and room from the validated token; supplied stay IDs are rejected when they do not match. Room orders, cleaning, grievances, service requests, bill/notifications are token-scoped. |
| Client asserted unverified online payment; payment and ledger could diverge | Placeholder Razorpay key; client-supplied payment identity/amount; ledger and `payments` writes used separate transactions | Portal payment now creates a settlement request only; it never reduces the bill. Staff payments validate finite positive amount, supported method, active stay and outstanding balance, then atomically write payment + ledger with a required idempotency key. Duplicate UPI transaction IDs are rejected. |
| Repeated checkout and served state could duplicate room/food charges | Checkout rewrote a closed stay and re-added room charge; every `served` request inserted a charge | Checkout is transactional/idempotent; served transitions write a single order ledger charge and same-state retries do not add another. |
| Unknown menu items, invalid quantities, zero-total orders, and retry duplicates | Unknown items were skipped and empty orders persisted; repeated client POSTs could create duplicate orders | Orders validate type, active stay, menu availability, integer quantity bounds, nonempty items, and positive total before inserting atomically. Required request idempotency keys and canonical request hashes return the original order on exact retries and reject key/body conflicts. |
| Private occupancy omitted from property totals | A private-room stay appeared occupied in room detail while property occupancy showed `0/12` | Occupancy metrics now include private-room units as well as tracked dorm beds; the dashboard distinguishes `Units` from beds. |
| Room/bed allocation races and booking-number collisions | Check-in did not enforce room/bed availability; booking number was `COUNT(*) + 1` in a separate request | Check-in allocates under `BEGIN IMMEDIATE`; private rooms and dorm beds are checked atomically. Booking number is assigned from the max sequence in that transaction. |
| Inventory could be driven below zero | Stock log inserted and stock incremented without checking item existence or available quantity | Atomic stock update rejects missing items and below-zero stock; quantities must be finite and positive. |
| Portal menu did not match backend and had invalid JavaScript | Static menu IDs/prices differed from database; an orphaned object literal caused parse failure | Removed stale menu literals and fatal syntax block; menu and prices render from the live available-menu endpoint. |
| Perool product API returned HTTP 500 | Query filtered `perool_products.is_active`, but schema defines `is_available` | Query corrected; empty, unseeded store data returns a valid empty state. Regression added. |
| Hardcoded contacts, places, Wi-Fi credentials and service ETAs | Portal included unsupported contact numbers, a Wi-Fi password, static distances and ETAs | Removed those claims. Contact/place/store views use canonical API records or show a clear unconfigured/ask-staff state. |
| Same-origin/LAN devices used localhost API base | Shared client defaulted to `http://localhost:8000` | API client defaults to the page origin; `localhost` is used only for `file://` development. CORS is disabled by default and only enabled for explicit `SP_CORS_ORIGINS`. |

## Security and business-policy limits

- No approved staff permission matrix was present. Authenticated active staff can use staff operations; **role-specific authorization is not invented** and needs owner approval before production.
- Seed data intentionally has no default staff PINs. Provision each account with `python scripts/set_staff_pin.py`. Existing plaintext PINs upgrade on successful login, but any legacy credentials should be rotated.
- `SP_TOKEN_SECRET` must be a durable random secret in `.env` for deployment. If unset, a random process secret is generated, invalidating sessions at restart.
- No payment gateway keys/provider verification, verified UPI QR, verified emergency/staff contacts, or approved location/menu scans were available. Online guest payment is deliberately disabled; settle through staff until payment integration is configured and verified.
- Test and UI verification used disposable SQLite databases and synthetic guest records only.

## Required personal-name scan

The required case-insensitive repository scan returned **0 matches** after the two mockup-only labels were neutralized.
