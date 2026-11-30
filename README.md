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

## Developer mode only for allowed users

`?debug=1` is honoured only for users in **Jinasena Access Rights / Developer Mode Allowed**
(`Jinasena_Access_Rights.group_developer_mode`); for anyone else `models/ir_http.py` switches
developer mode off on every request (after authentication, so a flag set on the login page does
not survive the login). The superuser is always allowed.

Developer mode never grants data access by itself (access rights and record rules still apply); it
shows technical menus, fields and tools.

After installing, tick **Developer Mode Allowed** on the users who need developer mode
(Settings > Users > Access Rights > Jinasena Access Rights). The group starts empty.
