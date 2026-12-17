# Jinasena : Access Rights

Access-right features for the Jinasena Odoo 17 apps. Functional module: it ships no business data.

## Forbidden page

Opening a page the user has no access to (a copied link, a menu, a URL typed in, the first page after
login) shows a **"You came to a forbidden page"** screen with a **Go to Apps** button, instead of
Odoo's access-error dialog over a blank screen.

- `static/src/forbidden/forbidden_page.js`: an `error_handlers` entry (sequence 90, before Odoo's
  RPC error dialog at 97) takes `odoo.exceptions.AccessError` when nothing is displayed yet or the
  user navigated in the last 5 seconds (page load, URL change, action / view switch), and opens the
  client action `jinasena_forbidden_page`.
- Access errors raised by buttons in the middle of work keep Odoo's normal dialog, which says what
  is missing.

## Locations Access

Tick **Restricted to Assigned Locations** (Settings > Users > Access Rights > Jinasena
Access Rights) on a user to limit them to the stock locations assigned to them:
*Users (Stock Location)* on the location, or **Assigned Locations** (section Locations
Access, on the user's **Access Rights** tab right under that tick): the same list.

| Restricted user sees | |
|---|---|
| Locations (every dropdown and list) | assigned locations and their sub-locations; Vendors, Customers, virtual and transit (Intransit) locations stay available |
| Warehouses, operation types | the warehouses of their locations (operation types without a warehouse stay available) |
| Stock levels | their locations, plus transit stock of their warehouses |
| Transfers, stock moves, moves history | from or to one of their locations, or a transit leg of their warehouse (Internal Transfer Request) |
| Repair orders | location or operation type in their locations / warehouses |
| Repair tickets | Return Receipt Location is one of theirs, or not set yet; Factory Repair tickets of a company whose Factory Repair Location is theirs, once sent to the factory |

- No location assigned = no stock location at all.
- The tick decides, whatever the user's role: it limits *where* the user works, Odoo's
  groups (Inventory / Settings Administrator, ...) decide *what* they may do. An
  Inventory Administrator who is ticked is limited to their locations; users not ticked
  see everything. Only the superuser (OdooBot) is never limited.
- The tick and Assigned Locations are in the Jinasena Access Rights section, which Odoo
  shows in developer mode (like every checkbox section); Users (Stock Location) on the
  location is always editable.
- Changes (ticking, assigning a location) apply at once: the cached record rules are cleared.
- Built as global record rules that only narrow for ticked users (`security/location_rules.xml`):
  Odoo ORs group rules, so a group rule could not restrict users who also have the broad
  stock / helpdesk group rules.
- Server flows that run as administrator (Internal Transfer Requests, Fix-repair) are not
  affected.

### Repair tickets: centre and factory steps

A repair ticket has two sides: the **centre** (its Return Receipt Location, where the
customer's item was received) and, for Factory Repair, the **factory** (the company's
Factory Repair Location, Settings > Fix Repair). A restricted user

| Button | may be clicked by |
|---|---|
| Send to Factory | users of the centre |
| Received at Factory | users of the factory |
| Send to Sales Centre | users of the factory |
| Received at Sales Centre | users of the centre |

- The other side does not see the button, and the server refuses it with a message
  naming the centre / factory (also when run from the RR server actions)
  (`models/helpdesk_ticket.py`).
- The factory sees a Factory Repair ticket from Sent to Factory on (Shipped Date set, or
  any later step); the centre sees it throughout.
- Users not restricted to assigned locations may click every button.

### Location policy (what a restricted user may save)

Documents that send items take the sending location / warehouse from the user's
assigned locations; documents that request or receive items take the requesting /
receiving one (an Internal Transfer Request is for their own location, from any
warehouse). Pre-filled on a new form, corrected when Odoo filled another warehouse,
refused when the user picked one (`models/location_policy.py`, list in `RULES`).

Only what the user enters is checked: a form save (`web_save`, with that form's
defaults / onchanges) or an import (`load`). Documents that code creates or fills from a
supporting document (a repair ticket's transfers, the supplying warehouse of a sales
line, ...) are not checked.

## Inventory roles

Settings > Users > Access Rights > **Inventory** is a dropdown of three roles:

| Role | What the user may do |
|---|---|
| Viewer | read transfers, moves, stock levels, lots, scrap, repair orders, ... - change nothing |
| Operator | the stock work: Odoo's standard Inventory / User rights (transfers, moves, stock levels, scrap, lots, returns, backorders, repair orders, replenishment) |
| Administrator | Inventory configuration; includes Operator |

- **Why:** on production Odoo's Inventory / User was made read-only by hand (2025-05/06), so
  everyone doing stock work had to be made Inventory Administrator.
- **Viewer** is Odoo's `stock.group_stock_user`, renamed. Its access rules stay read-only as
  production had them (`security/inventory_roles.xml`).
- **Operator** (`group_stock_operator`) gets the rights those rules have in standard Odoo
  (`security/ir.model.access.csv`).
- **Procurement groups:** Operator, Sales / User and Manufacturing / User may create them, so
  confirming a sales or manufacturing order no longer needs Inventory Administrator. Every
  other internal user keeps read-only.
- **Upgrades:** an upgrade of `stock` resets Odoo's own access rules, but it also upgrades
  this module, which sets them again.
- **Where, not what:** *Restricted to Assigned Locations* (above) still limits where any of
  these roles works.

## Developer mode only for allowed users

`?debug=1` is honoured only for users in **Jinasena Access Rights / Developer Mode Allowed**
(`Jinasena_Access_Rights.group_developer_mode`); for anyone else `models/ir_http.py` switches
developer mode off on every request (after authentication, so a flag set on the login page does
not survive the login). The superuser is always allowed.

Developer mode never grants data access by itself (access rights and record rules still apply); it
shows technical menus, fields and tools.

After installing, tick **Developer Mode Allowed** on the users who need developer mode
(Settings > Users > Access Rights > Jinasena Access Rights). The group starts empty.
