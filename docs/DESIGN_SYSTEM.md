# Stars & Pines V2 — Design System

## Brand and product principles

Editorial, botanical, tactile and mountain-inspired; pine green, warm paper, ochre, ink and botanical green. The codebase uses Playfair Display for display/serif headings and DM Sans for operational/body text. No VETiVER venue branding or imagery was used. The repository contained no menu scan assets, so content stays API-driven.

## Foundations

The Figma file contains a `S&P · Foundations` variable collection (Value mode), 19 scoped variables, four local text styles, and six reusable component primitives. CSS code syntax maps color/spacing values to web variables.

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
| Spacing | 4, 8, 12, 16, 24, 32 px |
| Radius | Card 14 px; pill 999 px |
| Type styles | `Type/Display`, `Type/Heading`, `Type/Body`, `Type/Label` |

Implemented CSS uses the same warm-paper/ink/pine/ochre system. Operational screens retain compact, high-contrast status controls; guest surfaces use readable mobile cards, a five-item bottom navigation, live prices and explicit settlement status.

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

All previews are exported PNG renders from the actual Figma nodes, not HTML captures or generated artwork. Browser-verified implementation screenshots are separate in [`app-previews/`](app-previews/).

## Interaction states represented

Placed / preparing / served kitchen states; positive and attention badges; active/available room and bed states; menu row/add and basket summary; settlement-with-staff and checkout-request states; cafe QR table context, order status and counter settlement. Guest values and menu prices are live API data rather than hardcoded design facts.
