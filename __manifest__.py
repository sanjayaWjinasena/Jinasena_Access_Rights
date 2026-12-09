{
    "name": "Jinasena : Access Rights",
    "version": "17.0.1.7.5",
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
  Assigned Locations on the user's Access Rights tab) and their sub-locations,
  everywhere: location, warehouse and operation-type dropdowns, stock levels,
  transfers, moves, repair orders and repair tickets of other locations are hidden.
  Vendors, Customers, virtual and transit (Intransit) locations stay available.
  The tick decides whatever the user's role (an Inventory or Settings administrator
  who is ticked is limited too); users not ticked see everything.
* Location policy for those users: documents that send items take the sending
  location / warehouse from their assigned locations (sales, deliveries, internal
  transfers, manufacturing components and finished goods, unbuild, scrap, repair
  orders, production schedule); documents that request or receive items take the
  requesting / receiving one the same way (Internal Transfer Requests: for their own
  location, from any warehouse; receipts, returns, material and purchase requests,
  purchase orders and agreements, purchase approvals, replenish, repair tickets).
  Pre-filled, limited and refused otherwise - for what the user enters in a form or
  imports; documents that code fills from a supporting document are not checked.
* Inventory roles (Settings > Users > Access Rights > Inventory):
  - Viewer (Odoo's Inventory / User, renamed) reads transfers, moves, stock levels,
    repair orders, ... but cannot change them - as production had it by hand;
  - Operator (new) does the stock work with Odoo's standard Inventory / User rights;
  - Administrator configures Inventory and includes Operator.
  Operator, Sales / User and Manufacturing / User may create procurement groups, so
  confirming sales and manufacturing orders no longer needs Inventory Administrator.
  Kept in code so an upgrade of stock cannot reset them.
* (i) on the user form: next to each access right on the Access Rights tab (and
  Assigned Locations / Allowed Apps) an (i) explains in plain words what it gives
  (models/group_info.py). Odoo's own "?" (debug mode) is unchanged.
* Developer mode (?debug=1) only for users in "Developer Mode Allowed"; for anyone
  else it is switched off on every request. Debug mode never grants data access by
  itself, but it shows technical menus, fields and tools.

The group starts empty: tick it on the users who need developer mode
(Settings > Users > Access Rights > Jinasena Access Rights).
""",
    "author": "Jinasena Agricultural Machinery (Pvt) Ltd.",
    "category": "Extra Tools",
    "license": "LGPL-3",
    "depends": [
        "base",
        "web",
        "stock",
        "repair",
        "helpdesk",
        "Fix-repair",
        # inventory roles: their standard access rules are set here
        "sale_stock",
        "mrp",
        "quality",
        "stock_barcode",
        "product_expiry",
        "stock_sms",
        "stock_delivery",
        "industry_fsm_stock",
    ],
    "data": [
        "security/access_rights_groups.xml",
        "security/inventory_roles.xml",
        "security/ir.model.access.csv",
        "security/location_rules.xml",
        "views/res_users_views.xml",
        "views/mrp_production_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "Jinasena_Access_Rights/static/src/forbidden/*",
            "Jinasena_Access_Rights/static/src/group_info/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
