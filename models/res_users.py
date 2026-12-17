"""Apps Access and Locations Access: per-user access settings."""

from odoo import api, fields, models

from .group_info import FIELD_INFO

APP_ADMIN_GROUP = "base.group_system"
LOCATION_GROUP = "Jinasena_Access_Rights.group_location_restricted"


class ResUsers(models.Model):
    _inherit = "res.users"

    jin_app_ids = fields.Many2many(
        "ir.ui.menu",
        "jin_res_users_app_rel",
        "user_id",
        "menu_id",
        string="Allowed Apps",
        domain=[("parent_id", "=", False)],
        groups="base.group_erp_manager",
        help="Apps (home-screen tiles) this user may open. An app that is not ticked "
        "is hidden with all its menus, and its screens show the forbidden page. "
        "Settings administrators always see every app.",
    )

    # Location access: the same table as stock.location "Users (Stock Location)"
    # (BugFix-Stock / Fix-repair), seen from the user, so locations can be assigned on
    # the user form as well.
    jin_stock_location_ids = fields.Many2many(
        "stock.location",
        "stock_location_users_stock_location_rel",
        "user_id",
        "location_id",
        string="Assigned Locations",
        groups="base.group_erp_manager",
        help="Stock locations this user is assigned to (the same list as Users (Stock "
        "Location) on each location). With 'Restricted to Assigned Locations' ticked, "
        "the user only sees these locations and their sub-locations, with their stock "
        "levels, transfers, moves, repair orders and repair tickets; a restricted user "
        "with no location sees no stock location. Users of a warehouse (assigned to "
        "one of its locations) may act on its Internal Transfer Requests. The tick "
        "limits where the user works, whatever their role (Inventory or Settings "
        "administrators included); users not ticked see everything.",
    )
    jin_location_restricted = fields.Boolean(
        compute="_compute_jin_location_access",
        help="Ticked 'Restricted to Assigned Locations' (whatever the user's role).",
    )
    jin_allowed_location_ids = fields.Many2many(
        "stock.location", compute="_compute_jin_location_access"
    )
    jin_allowed_warehouse_ids = fields.Many2many(
        "stock.warehouse", compute="_compute_jin_location_access"
    )
    jin_factory_company_ids = fields.Many2many(
        "res.company",
        compute="_compute_jin_location_access",
        help="Companies whose Factory Repair Location (Settings > Fix Repair) is one "
        "of this user's assigned locations: the user sees those companies' Factory "
        "Repair tickets once they are sent to the factory.",
    )

    def _jin_location_unrestricted(self):
        """Not limited to assigned locations: not ticked "Restricted to Assigned
        Locations", or the superuser (OdooBot). The tick is about *where* the user
        works and applies whatever their role: Odoo's groups (Inventory / Settings
        Administrator, ...) decide *what* they may do."""
        self.ensure_one()
        return self._is_superuser() or not self.has_group(LOCATION_GROUP)

    def _jin_is_location_admin(self):
        """Old name of _jin_location_unrestricted (kept for callers of that name)."""
        return self._jin_location_unrestricted()

    def _jin_assigned_locations(self):
        """(location ids, warehouse ids) assigned to this user: the locations whose
        "Users (Stock Location)" contains the user, with all their sub-locations, and
        their warehouses. Plain SQL on purpose: reading stock.location through the ORM
        would apply the record rules of security/location_rules.xml (which use this)."""
        self.ensure_one()
        self.env["stock.location"].flush_model(
            ["location_id", "parent_path", "warehouse_id", "users_stock_location"]
        )
        self.flush_model(["jin_stock_location_ids"])
        self.env.cr.execute(
            """
            SELECT DISTINCT sub.id, sub.warehouse_id
              FROM stock_location_users_stock_location_rel rel
              JOIN stock_location loc ON loc.id = rel.location_id
              JOIN stock_location sub ON sub.parent_path LIKE loc.parent_path || '%%'
             WHERE rel.user_id = %s
            """,
            [self.id],
        )
        rows = self.env.cr.fetchall()
        return [r[0] for r in rows], sorted({r[1] for r in rows if r[1]})

    @api.model
    def _jin_factory_repair_locations(self):
        """{company id: Factory Repair Location id} from the Fix-repair setting
        (ir.config_parameter fix_repair.factory_repair_location.<company id>)."""
        prefix = "fix_repair.factory_repair_location."
        params = (
            self.env["ir.config_parameter"]
            .sudo()
            .search_read([("key", "=like", prefix + "%")], ["key", "value"])
        )
        result = {}
        for param in params:
            company, location = param["key"][len(prefix) :], param["value"]
            if company.isdigit() and (location or "").isdigit():
                result[int(company)] = int(location)
        return result

    def _compute_jin_location_access(self):
        """Used by the record rules of security/location_rules.xml."""
        Location = self.env["stock.location"]
        factories = None
        for user in self:
            restricted = bool(user.id) and not user._jin_location_unrestricted()
            location_ids, warehouse_ids = (
                user._jin_assigned_locations() if restricted else ([], [])
            )
            user.jin_location_restricted = restricted
            user.jin_allowed_location_ids = Location.browse(location_ids)
            user.jin_allowed_warehouse_ids = self.env["stock.warehouse"].browse(
                warehouse_ids
            )
            company_ids = []
            if location_ids:
                if factories is None:
                    factories = self._jin_factory_repair_locations()
                own = set(location_ids)
                company_ids = [c for c, loc in factories.items() if loc in own]
            user.jin_factory_company_ids = self.env["res.company"].browse(company_ids)

    def write(self, vals):
        res = super().write(vals)
        if "jin_app_ids" in vals or "jin_stock_location_ids" in vals:
            # the menus a user sees (ir.ui.menu.load_menus) and the record rules
            # (ir.rule._compute_domain) are cached per user; Odoo clears those caches
            # only when groups change, not for these fields
            self.env.registry.clear_cache()
        return res

    def _jin_sees_all_apps(self):
        self.ensure_one()
        return self._is_superuser() or self.has_group(APP_ADMIN_GROUP)

    @api.model
    def _jin_allowed_app_ids(self, uid):
        """Root menu ids the user may open; None means every app."""
        user = self.sudo().browse(uid)
        if user._jin_sees_all_apps():
            return None
        return set(user.jin_app_ids.ids)

    # ---- (i) on the Access Rights tab: what each access right gives, in plain text
    @api.model
    def _get_view_field_attributes(self):
        return super()._get_view_field_attributes() + ["jin_info"]

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        res = super().fields_get(allfields, attributes=attributes)
        if attributes and "jin_info" not in attributes:
            return res
        info = self.env["res.groups"].sudo()._jin_group_info()
        for name, description in res.items():
            if name.startswith("in_group_"):
                text = info.get(int(name[9:]))
            elif name.startswith("sel_groups_"):
                # one paragraph per choice, in the dropdown's order
                choices = description.get("selection") or [
                    (int(gid), "") for gid in name[11:].split("_")
                ]
                groups = self.env["res.groups"].sudo()
                text = "\n\n".join(
                    f"{label or groups.browse(gid).name}: {info[gid]}"
                    for gid, label in choices
                    if gid in info
                )
            else:
                text = FIELD_INFO.get(name)
            if text:
                description["jin_info"] = text
        return res

    @api.model
    def _get_view(self, view_id=None, view_type="form", **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == "form":
            self._jin_place_locations_access(arch)
        return arch, view

    @api.model
    def _jin_place_locations_access(self, arch):
        """Put Assigned Locations right under the "Restricted to Assigned Locations"
        tick, in the Jinasena Access Rights section of the Access Rights tab.

        The tick is a field of the group list Odoo generates (in_group_<group id>),
        which a view cannot target by name, so the block that
        views/res_users_views.xml adds at the end of the tab is moved here, after the
        last group of that section. When the tick is not in this form, the block
        stays where the view put it."""
        block = arch.find(".//group[@name='jin_locations_access']")
        group = self.env.ref(LOCATION_GROUP, raise_if_not_found=False)
        if block is None or not group:
            return
        # the visible tick: Odoo also adds a hidden copy of every group field at the
        # top of the generated view (so defaults are saved on create)
        tick = next(
            (
                f
                for f in arch.iterfind(f".//field[@name='in_group_{group.id}']")
                if f.getparent().tag == "group" and f.get("invisible") != "1"
            ),
            None,
        )
        if tick is None:
            return
        anchor = tick.getparent()
        while anchor.getnext() is not None and anchor.getnext().tag == "group":
            anchor = anchor.getnext()
        block.attrib.pop("string", None)  # inside the section: no heading of its own
        anchor.addnext(block)
