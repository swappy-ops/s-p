# Stars & Pines V2 — Design System

## Brand and product principles

The interface speaks the language of the venue's printed menu: a deep pine ground, sand panels set inside it, gold frames and rules, wide-tracked uppercase display type, dotted leaders between a name and its price, and botanical line art. Editorial and tactile, but operational first: every screen still has to be readable at a glance during service.

Type is Playfair Display for display and section rules, EB Garamond italic for descriptive and human lines, and DM Sans for controls, labels and figures. Prices use the rupee sign, never "INR".

The language was derived by reading the physical menu spreads, not by copying assets from them. No venue logo, photograph or artwork was reproduced. The circular grass emblem is an original line drawing written for this codebase, and the menu "art plates" are CSS gradients, not images, so the app ships without binary assets.

## Foundations

Shared tokens and components live in [`shared/vetiver.css`](../shared/vetiver.css), linked by all four apps after their own inline styles.

| Token | Value | Role |
|---|---|---|
| `--v-ground` | `#1D3A33` | Page ground |
| `--v-ground-deep` | `#152B26` | Recessed panels, art plate field |
| `--v-ground-soft` | `#24463D` | Hover on dark |
| `--v-panel` | `#CDBD8E` | Sand panel surface |
| `--v-panel-soft` | `#D9CBA2` | Inputs, chips, nested sand |
| `--v-panel-deep` | `#C2B07C` | Pressed sand |
| `--v-gold` | `#EAA93E` | Rules, frames, primary action |
| `--v-gold-soft` | `#F2C46E` | Primary action hover |
| `--v-cream` | `#F2EBDC` | Text on ground |
| `--v-ink` | `#1D3A33` | Text on sand |
| `--v-ink-soft` | `rgba(29,58,51,.68)` | Secondary text on sand |
| `--v-muted` | `#9AA89E` | Secondary text on ground |
| `--v-line` | `rgba(234,169,62,.38)` | Hairline on ground |
| `--v-line-ink` | `rgba(29,58,51,.28)` | Hairline on sand |
| `--v-green` | `#4A8A62` | Positive (ground); `#2F6B45` on sand |
| `--v-red` | `#C45A5A` | Negative (ground); `#A33F3F` on sand |
| `--v-alert` | `#D4885A` | Attention |
| Radius | `0` | Corners are square; the double rule carries the edge |
| Spacing | 4, 8, 12, 16, 24, 32 px | Unchanged |

Sand panels carry a **double rule**: a 1px ink border plus an inset ring (`inset 0 0 0 4px <panel>, inset 0 0 0 5px rgba(29,58,51,.45)`). This is the single most recognisable detail in the language and is applied to cards, panels, the bill, the invoice and the QR card.

## Components

| Class | Purpose |
|---|---|
| `.v-display` | Uppercase Playfair display text, `letter-spacing .22em` |
| `.v-eyebrow` | Small tracked sans label above a heading |
| `.v-rule` | Section title flanked by dotted rules (`···· TITLE ····`); `--ink` variant on sand |
| `.v-panel` | Sand surface with double rule; `--dark` inverts to ground with a gold rule |
| `.v-row` | Leader row: number, name, italic description, dotted leader, price, action |
| `.v-emblem` | Grass mark in a double ring, with tracked word and italic sub-line |
| `.v-corner` | Botanical line art, `--tl` / `--br`, at `opacity .32` |
| `.v-page` | Page letter marker (`[A]`, `[B]`), echoing the printed menu |
| `.v-plates` / `.v-plate--1..6` | Square framed art grid, gold frame with an inset second frame |
| `.v-symbols` / `.v-symbol` | Diet and service legend with 13px line icons |
| `.v-btn` | Gold fill, ink text, uppercase `.18em`; `--ghost`, `--ink`, `--sm`, `--block` |
| `.v-chip` | Bordered status pill, square, `--ok` / `--wait` / `--bad` / `--mute` |
| `.v-field` / `.v-input` | Sand label and input; `--dark` for fields on the ground |

Motion is limited to colour and transform transitions on controls. `prefers-reduced-motion` removes them. The kitchen pulse animations were dropped in favour of a static 3px status rule on the leading edge.

## Per-app mapping

| App | Ground | Panels | Notes |
|---|---|---|---|
| `guest-portal` | `--v-ground` | Cards, bill, invoice, menu and legend are sand panels | Access screen is an emblem over a sand form panel. Menu tab opens on a 2×2 art-plate grid, then leader rows numbered `01`, `02`… with dotted leaders, then a sand Symbols panel. Bottom nav is gold on ground. |
| `cafe-app` | `--v-ground` | Menu, cart and order state are sand panels | Header carries the emblem. Categories are dotted rules inside the menu panel. Rows are leader rows. |
| `family-app` | `--v-ground` | Stat cards, room cards, order cards, inventory and bill are sand panels | Header carries the emblem. Tabs are gold on ground. Kitchen status is a 3px leading rule, not a blink. |
| `guest-entry` | `--v-ground` | Form and QR card are sand panels | Emblem above a tracked brand line. The QR is rendered in ink on sand (`#1D3A33` on `#CDBD8E`). |

## Known gaps against the language

- The staff sign-in modal injected by [`shared/api.js`](../shared/api.js) (`#sp-staff-login`) still carries its own inline light theme (`#f6f1ea` card, `#1f2f1d` button, 16px radius). It is the one surface in the product that has not been brought into the Vetiver system. It is deliberately left alone in this pass.
- `docs/DESIGN_SYSTEM.md` tokens below and the Figma foundations predate this alignment. The Figma variable collection still holds the light-paper values.

## Figma foundations (pre-alignment)

The Figma file contains a `S&P · Foundations` variable collection (Value mode), 19 scoped variables, four local text styles, and six reusable component primitives. These were captured against the earlier light-paper system and have **not** been re-synced to the Vetiver tokens above.

| Token | Value |
|---|---|
| `color/pine` | `#1F2F1D` |
| `color/forest` | `#162214` |
| `color/botanical` | `#4A6741` |
| `color/paper` | `#F6F1EA` |
| `color/cream` | `#FFFDF9` |
| `color/ink` | `#1A1714` |
| `color/ochre` | `#C4A55A` |
| `color/mist` | `#E8E2D8` |
| `color/sage` | `#4A8A62` |
| `color/clay` | `#D4885A` |
| `color/rose` | `#B05050` |
| Radius | Card 14 px; pill 999 px |
| Type styles | `Type/Display`, `Type/Heading`, `Type/Body`, `Type/Label` |

## Reusable Figma components

- `Action / Primary`
- `Action / Secondary`
- `Status / Positive`
- `Status / Attention`
- `Surface / Menu Row`
- `Surface / Inventory Row`

Screen text remains editable text layers; the component primitives are editable instances. A component-property binding attempt failed with the exact Figma error `Can only set component property references on symbol sublayer`; the delivered components use separate editable text overlays rather than flattened screen images.

## Surfaces and frames

Figma file: [Stars & Pines V2 — Product Experiences](https://www.figma.com/design/ifONMkM38BQ9gmGg36emKZ)

| Surface | Frame | Size | Verified preview |
|---|---|---:|---|
| Guest Dashboard | `3:71` — Operational overview | 1440×900 | [dashboard.png](figma-previews/dashboard.png) |
| Family App | `3:148` — Kitchen queue and inventory | 1280×900 | [family-desktop.png](figma-previews/family-desktop.png) |
| Family App | `3:202` — Kitchen and inventory, tablet | 1024×900 | [family-tablet.png](figma-previews/family-tablet.png) |
| Guest App | `3:287` — Home | 390×844 | [guest-home.png](figma-previews/guest-home.png) |
| Guest App | `3:312` — Services | 390×844 | [guest-services.png](figma-previews/guest-services.png) |
| Guest App | `3:343` — Menu and order | 390×844 | [guest-menu.png](figma-previews/guest-menu.png) |
| Guest App | `3:371` — Bill and checkout request | 390×844 | [guest-bill.png](figma-previews/guest-bill.png) |
| Cafe App | `3:429` — Menu and QR ordering | 390×844 | [cafe-menu.png](figma-previews/cafe-menu.png) |
| Cafe App | `3:451` — Order status | 390×844 | [cafe-status.png](figma-previews/cafe-status.png) |

All previews are exported PNG renders from the actual Figma nodes, not HTML captures or generated artwork. Browser-verified implementation screenshots are separate in [`app-previews/`](app-previews/) and predate the Vetiver alignment.

## Interaction states represented

Placed / preparing / served kitchen states; positive and attention chips; active/available room and bed states; menu row/add and basket summary; settlement-with-staff and checkout-request states; cafe QR table context, order status and counter settlement. Guest values and menu prices are live API data rather than hardcoded design facts.

## Verification

Rendered in headless Chrome at 390×900 (mobile) and 1100×900 (desktop) against a seeded disposable database: guest portal access, home, menu and bill; cafe menu and cart; family dashboard; guest entry. No horizontal overflow at 390px; leader rows, double rules, emblem and art plates render as specified.
