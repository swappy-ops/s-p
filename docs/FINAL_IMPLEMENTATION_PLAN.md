# Final Implementation Plan — Executed

**Status:** Implementation and test plan completed for the confirmed four surfaces. Production release remains blocked by the confirmations below.

## Scope

1. Guest Dashboard — overview tab in `family-app/index.html`.
2. Family App — kitchen, occupancy, inventory and staff operations in the same `family-app/index.html` application.
3. Guest App — `guest-portal/index.html`.
4. Cafe App — new `cafe-app/index.html`, served at `/cafe/` and connected to the existing cafe-ordering API.

The Guest Dashboard and Family App remain distinct Figma frames in one shared application. No public marketing website content or configuration was changed.

## Execution record

- [x] Capture baseline and scope: protected archive SHA-256 manifest, current API/schema/frontends, empty menu-scan directories, legacy mockup role and baseline reviewed.
- [x] Repair P0 security: PIN hashing and redacted responses, staff session signing/expiry, staff-only API gate, login attempt throttling, guest token-to-stay scoping, same-origin API and default-deny CORS.
- [x] Repair financial and order integrity: validated staff payments, required idempotency key, single-transaction payments + ledger, UPI transaction duplicate guard, room charge and food charge idempotency, menu and quantity validation, guest checkout request flow.
- [x] Repair storage/occupancy/inventory: repeat-safe schema initialization and additive column migration, stable unique booking sequence, transactional room/bed allocation, private-room occupancy metrics, nonnegative inventory.
- [x] Implement interfaces: management overview and operational styling in the shared Family App; API-backed mobile Guest App workflows; Cafe QR menu/order/status experience.
- [x] Build the authenticated Figma file, tokens, reusable component primitives, all required surface screens, tablet operations frame, and exported/inspected Figma frame PNGs.
- [x] Run unit/regression suite, JavaScript syntax checks, disposable-database live-server E2E, browser smoke checks and protected-file hash comparison.
- [x] Run final case-insensitive personal-name scan; no matches remain.

## Release gates still requiring owner/environment input

- Confirm which staff roles may check guests in/out, take payments, change stock, and transition orders. The implementation currently requires authentication but intentionally does not invent role permissions.
- Provision real staff PINs securely; set a durable random `SP_TOKEN_SECRET` and trusted `SP_CORS_ORIGINS` only if a cross-origin client is actually needed.
- Confirm the canonical menu and prices. `assets/menu/` and `assets/scans/` had no scans; the UI displays the database’s current available records only.
- Confirm emergency, staff, transport, places and Wi-Fi data; the app does not present unsupported values as facts.
- Configure and verify a payment provider if guests are expected to pay online. No provider or verified QR was present, so the portal does not claim a payment succeeded.
- Verify production network/TLS, backup/restore, migration against a production copy, and release/deployment behavior. None was run against production data.

See [`TEST_AND_RELEASE_REPORT.md`](TEST_AND_RELEASE_REPORT.md) for exact evidence and statuses.
