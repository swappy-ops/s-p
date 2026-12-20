# Test and Release Report

**Date:** 2026-10-18  
**Overall production readiness:** **NOT READY** — see release gates below.

## Separate delivery statuses

| Gate | Status | Evidence |
|---|---|---|
| In-scope implementation | **Complete** | Backend security/integrity changes, shared Family App management/operations UI, API-backed Guest App, new Cafe App. |
| Figma creation | **Complete with discovery limitation** | [Stars & Pines V2 — Product Experiences](https://www.figma.com/design/ifONMkM38BQ9gmGg36emKZ) created through the authenticated Figma integration. |
| Figma render verification | **Complete** | Nine real Figma frame PNGs exported and visually inspected in `docs/figma-previews/`. |
| Application visual verification | **Complete for available local flows** | Responsive Family, Guest Entry/Guest Portal and Cafe app checked in the live browser against a disposable database. Screenshots are in `docs/app-previews/`. |
| Production readiness | **Blocked** | Durable deployment secret, staff role matrix, canonical business data, payment provider decision, production backup/restore and deployment gates remain unverified. |

## Tests executed

| Command / environment | Result |
|---|---|
| `python -m pytest -q` | **16 passed**, 0 failed; includes the existing phase-0 suite and `tests/test_security_integrity.py`. No deprecation warnings in the final run. |
| `python -m compileall -q api scripts tests` | **Passed**, exit code 0. |
| `node --check` on extracted inline scripts and `shared/api.js` | **5/5 passed:** `family-app.js`, `guest-portal.js`, `guest-entry.js`, `cafe-app.js`, `shared-api.js`. |
| Repeated `init_db()` against a disposable database | **Passed**; two consecutive initializations succeed. Covered by pytest and direct check. |
| `python tests/test_e2e.py` | **20 passed, 0 failed** against disposable SQLite database `starsandpines-release-final.db`, server `127.0.0.1:18768`. Test-only PIN was provisioned only in that disposable DB; no real guest records were used. Test databases and logs were removed after verification. |

The live E2E run covered health, staff login, room availability, check-in, portal-token validation, live menu, guest order and idempotent order retry, kitchen queue/serve, guest service request, bill, idempotent staff payment, Cafe QR order/status, checkout, token deactivation and post-checkout dashboard. Occupancy was `1/16` before checkout and `0/16` after checkout.

## GitHub port validation

The supplied GitHub repository was cloned from clean `main` commit `4d59930fddb57d0a190819f921baea05ccee687a`. Because it differed from the non-Git OneDrive workspace, the implementation was ported onto branch `feat/stars-pines-v2-secure-workflows` rather than replacing `main`. The port excludes the remote archive/public-site files and unrelated provision/assets changes. On the branch clone, `python -m pytest -q` reported **16 passed**, `python -m compileall -q api scripts tests` passed, and the live E2E script reported **20 passed, 0 failed** against a disposable database. The remote-main archive manifest `PROTECTED_BASELINE_GITHUB_MAIN.sha256` compares **9/9 unchanged** after the port.

Focused regressions also verify unauthorized staff routes, PIN redaction/legacy hash upgrade/login throttling, cross-stay token rejection, invalid/unknown/zero menu orders, exact-retry order idempotency and request-key conflicts, duplicate serving, duplicate/over-balance payments, duplicate UPI transaction IDs, repeated checkout, private-room/dorm-bed allocation, occupancy units, inventory nonnegative stock, canonical menu filtering, and Perool API schema correctness.

### Earlier failed attempts (resolved)

- Initial pytest collection executed the live-server E2E script at import time. It is now guarded by `if __name__ == "__main__"`; final pytest collection passes.
- Early Windows E2E runs hit the CP1252 console on checkmark/rupee output. The runner now prints ASCII-only status/currency text.
- A repeated E2E attempt reused one idempotency key for a different stay and was correctly rejected. The runner now generates a unique test key per run and reuses it only for its retry check; the final clean-database run passed.
- An initial large Figma construction script had a syntax error and created no nodes. It was split into smaller safe construction calls; all final frames are present and rendered.
- `bash -n setup.sh` / `bash -n start.sh` could not execute: `WSL (9 - Relay) ERROR: CreateProcessCommon:817: execvpe(/bin/bash) failed: No such file or directory`. These shell-script checks are **not claimed as passing**.
- Figma component text-property binding failed with `Can only set component property references on symbol sublayer`. The script was reworked to use local editable component primitives with editable text overlays; all target frames and real renders were then created successfully.

## Figma deliverable and actual renders

**File URL:** [https://www.figma.com/design/ifONMkM38BQ9gmGg36emKZ](https://www.figma.com/design/ifONMkM38BQ9gmGg36emKZ)

The Figma integration returned the file URL and file key; `get_metadata` verified the page and full editable frame tree. Each PNG below was exported from its actual Figma node with Figma screenshot tooling and visually inspected:

- [Foundation tokens and components](figma-previews/foundations.png)
- [Guest Dashboard overview](figma-previews/dashboard.png)
- [Family App kitchen and inventory — desktop](figma-previews/family-desktop.png)
- [Family App kitchen and inventory — tablet](figma-previews/family-tablet.png)
- [Guest App home](figma-previews/guest-home.png)
- [Guest App services](figma-previews/guest-services.png)
- [Guest App menu/order](figma-previews/guest-menu.png)
- [Guest App bill](figma-previews/guest-bill.png)
- [Cafe App QR menu/order](figma-previews/cafe-menu.png)
- [Cafe App order status](figma-previews/cafe-status.png)

**Existing-file discovery limitation:** the Figma browser tab redirected to `https://www.figma.com/login?is_not_gen_0=true`. The authenticated Figma integration exposed `whoami`, library search and file/node operations but no account file-list/search operation. Thus it was not possible to inspect existing Stars & Pines files before creating this file. The integration did return one team plan and the newly created file was verified by metadata and rendered frames. This discovery limitation is not hidden or treated as a successful reuse check.

## Live app visual checks

- Family Dashboard rendered with staff sign-in, occupancy, active stays and responsive room/bed grid; Kitchen and Inventory tabs rendered and loaded server data.
- Guest Entry dynamically loaded available rooms; a synthetic guest was checked in and a QR/token generated. The token opened the Guest App and the current API menu rendered with backend prices.
- Cafe page opened from `?table=...`, loaded the backend menu and submitted an order; the order status endpoint returned `pending` with the correct menu snapshot and total.
- Playwright snapshots were inspected for Family Dashboard/Operations, Guest Entry check-in/QR, Guest App access/menu and Cafe QR ordering/status. Sanitized app screenshots are saved in `docs/app-previews/`; no guest token/name screenshot was retained.
- Initial visual review found and fixed the false private-room occupancy total; Perool route errors found in browser console were fixed and covered by pytest. A harmless default favicon 404 observed in an earlier browser session was addressed with an inline Stars & Pines favicon in the four app pages.

## Protected public-site hash verification

Source-workspace baseline: [`PROTECTED_BASELINE.sha256`](PROTECTED_BASELINE.sha256). GitHub `main` baseline before porting: [`PROTECTED_BASELINE_GITHUB_MAIN.sha256`](PROTECTED_BASELINE_GITHUB_MAIN.sha256), commit `4d59930fddb57d0a190819f921baea05ccee687a`.  
Final comparisons: **9/9 source-workspace files unchanged** and **9/9 GitHub-main files unchanged**, including both `archive/firebase-version/index.html` files and each snapshot's other archived pages/scripts/config. Both manifests were compared by SHA-256 after implementation/porting.

The root legacy dashboard mockup is not part of this public-site protected set. After checking its role and recording its pre-edit digest, only two staff-name labels were neutralized as required; no redesign or functionality change was made there.

## Required name scan

Final case-insensitive repository scan: **0 matches**.

## Files changed

- API: `api/db.py`, `api/main.py`, `api/schema.sql`, `api/security.py`, `api/utils/time.py`, `api/routes/__init__.py`, repositories `cleaning.py`, `grievances.py`, `inventory.py`, `ledger.py`, `notifications.py`, `orders.py`, `requests.py`, `rooms.py`, `staff.py`, `stays.py`, `tokens.py`, services `billing_service.py`, `guest_service.py`, `inventory_service.py`, `kitchen_service.py`, `occupancy_service.py`, `orders.py`, `stay_service.py`.
- Interfaces/client: `family-app/index.html`, `guest-portal/index.html`, `guest-entry/index.html` (limited check-in integration), `cafe-app/index.html` (new), `shared/api.js`.
- Provisioning/tests/docs: `.env.example`, `README.md`, `setup.bat`, `setup.sh`, `start.bat`, `start.sh`, `scripts/seed.py`, `scripts/set_staff_pin.py` (new), `tests/test_e2e.py`, `tests/test_security_integrity.py` (new), `stars-and-pines-dashboard.html` (two text-only name removals), this documentation, protected hash manifest, Figma and app preview PNGs.

## Release blockers

1. Confirm and configure role-based permissions; no role matrix was available, so authorization is authenticated-staff-only for now.
2. Provision/rotate actual staff PINs and set a durable high-entropy `SP_TOKEN_SECRET` outside source control.
3. The login throttle is process-local; deployments with multiple workers need a shared/reverse-proxy rate limit and trusted proxy configuration.
4. Confirm canonical menu prices, contact data, local guide data, and any guest network details. The repository scan sources were empty and seed values have not been owner-verified.
5. Decide and configure a payment provider before advertising online payment. Portal online/QR payment is intentionally unavailable; staff settlement is the only recorded payment path.
6. Verify deployment TLS/trusted-origin policy, production backup and restore, operational secrets and a production-copy migration rehearsal. No real production database was opened or modified.
7. Existing Figma file discovery/reuse remains unverified because the authenticated Figma browser session was unavailable and no file-list/search API was exposed.

## Post-report fixes (20 December 2026)

Re-verified: `python -m pytest -q` → 16 passed; `python tests/test_e2e.py` → 20 passed, 0 failed; `node --check` on all edited inline scripts → clean; staff-wide request queue, menu toggle and `/dashboard/` validated against a disposable database with live HTTP checks.

Fixed since the report above:

1. **Dead-end guest requests (the largest hole).** `GET /api/grievances` and `GET /api/service-requests` now accept no `stay_id` and return the staff-wide open queue annotated with guest and room names. The Family App gained a **Requests tab** (badge count, resolve/done/decline actions) and the Operations Board renders the same queue. Previously these flows were write-only: guests could file complaints, cleaning and concierge requests that no staff screen could read.
2. **`/dashboard/` was a Firebase-era relic.** It loaded `firebase-app-compat.js` against the abandoned `stars-and-pines-ridge` RTDB and showed no V2 data. It is now a live operations board on the FastAPI API, in the Vetiver design language (`shared/vetiver.css`).
3. **Sessions died on restart.** `SP_TOKEN_SECRET` now falls back to a persisted file beside the database (`.sp_token_secret`) instead of a random per-process value, so staff logins survive restarts on hosts without env configuration. Setting the env var explicitly remains the recommendation for shared servers.
4. **Guest portal failed silently.** Order polling now distinguishes an expired token (clear "Access ended" overlay), a cold/unreachable server (offline banner, retry), and code validation errors (cold-start message no longer says "invalid code"). Serving `guest-portal/old guest-portal.html` (stale pre-audit file) is removed; the path returns 404.
5. **Order-ready alert.** The portal shows a persistent "Just served" banner when an active order turns served, while the tab is open (push/WhatsApp still absent, per blockers).
6. **Menu sold-out had no UI.** `POST /api/menu/{id}/toggle` is now reachable from the Family App inventory tab.
7. **Backups were unsafe.** `scripts/backup.py` uses the SQLite online backup API (WAL-safe), honours `SP_BACKUP_DIR`, and `scripts/restore.py` (new) verifies `PRAGMA integrity_check` before restoring and keeps a safety copy of the current database.
8. **Vetiver design language** extracted from the property's printed menu (`docs/DESIGN_SYSTEM.md`) is applied across guest entry, guest portal, family app and cafe via the shared `shared/vetiver.css`.

Still open from the blockers above: role matrix (any authenticated staff can do everything), payment provider, WhatsApp sender, reservations/GST/refunds/audit log, process-wide rate limit across workers, and the stale `provision/` Firebase-era deployment files.
