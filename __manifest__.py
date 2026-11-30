{
    "name": "Jinasena : Access Rights",
    "version": "17.0.1.1.1",
    "summary": "Access-right features: forbidden page for links without access, "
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
* Developer mode (?debug=1) only for users in "Developer Mode Allowed"; for anyone
  else it is switched off on every request. Debug mode never grants data access by
  itself, but it shows technical menus, fields and tools.

The group starts empty: tick it on the users who need developer mode
(Settings > Users > Access Rights > Jinasena Access Rights).
""",
    "author": "Jinasena Agricultural Machinery (Pvt) Ltd.",
    "category": "Extra Tools",
    "license": "LGPL-3",
    "depends": ["base", "web"],
    "data": [
        "security/access_rights_groups.xml",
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
