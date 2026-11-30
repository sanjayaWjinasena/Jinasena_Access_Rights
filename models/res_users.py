"""Apps Access: the apps (home-screen tiles) each user may use."""

from odoo import api, fields, models

APP_ADMIN_GROUP = "base.group_system"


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

    def write(self, vals):
        res = super().write(vals)
        if "jin_app_ids" in vals:
            # the menus a user sees are cached per user (ir.ui.menu.load_menus);
            # Odoo clears that cache only when groups change, not for these ticks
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
