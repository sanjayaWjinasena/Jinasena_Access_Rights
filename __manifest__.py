{
    "name": "Jinasena : Access Rights",
    "version": "17.0.1.5.0",
    "summary": "Access-right features: forbidden page, apps access, locations access, "
    "developer mode only for allowed users.",
    "description": """
Jinasena access-right features (more to follow):

* Forbidden page: opening a page the user has no access to (a copied link, a menu, a
  URL typed in) shows a "Forbidden page" screen with a button back to the Apps
  page, instead of Odoo's access-error dialog over a blank screen.
* Apps Access: a tab on the user form with one tick per app (home-screen tile).
  Apps that are not ticked are hidden with their menus and their screens show the
  forbidden page. Settings administrators always see every app. Users start with
  no app ticked.
* Locations Access: users ticked "Restricted to Assigned Locations" only see the
  stock locations assigned to them (Users (Stock Location) on the location, or
  Assigned Locations on the user's Access Rights tab) and their sub-locations, everywhere: location,
  warehouse and operation-type dropdowns, stock levels, transfers, moves, repair orders
  and repair tickets of other locations are hidden. Vendors, Customers, virtual and
  transit (Intransit) locations stay available. The tick decides whatever the user's
  role (an Inventory or Settings administrator who is ticked is limited too); users not
  ticked see everything.
* Location policy for those users: documents that send items take the sending
  location / warehouse from their assigned locations (sales, deliveries, internal
  transfers, manufacturing components and finished goods, unbuild, scrap, repair
  orders, production schedule); documents that request or receive items take the
  requesting / receiving one the same way (Internal Transfer Requests: for their own
  location, from any warehouse; receipts, returns, material and purchase requests,
  purchase orders and agreements, purchase approvals, replenish, repair tickets).
  Pre-filled, limited and refused otherwise - for what the user enters in a form or
  imports; documents that code fills from a supporting document are not checked.
* Developer mode (?debug=1) only for users in "Developer Mode Allowed"; for anyone
  else it is switched off on every request. Debug mode never grants data access by
  itself, but it shows technical menus, fields and tools.

The group starts empty: tick it on the users who need developer mode
(Settings > Users > Access Rights > Jinasena Access Rights).
""",
    "author": "Jinasena Agricultural Machinery (Pvt) Ltd.",
    "category": "Extra Tools",
    "license": "LGPL-3",
    "depends": ["base", "web", "stock", "repair", "helpdesk", "Fix-repair"],
    "data": [
        "security/access_rights_groups.xml",
        "security/location_rules.xml",
        "views/res_users_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "Jinasena_Access_Rights/static/src/forbidden/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
