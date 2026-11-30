"""Hide the apps a user is not allowed to open (Apps Access)."""

from odoo import api, models


class IrUiMenu(models.Model):
    _inherit = "ir.ui.menu"

    @api.model
    def _visible_menu_ids(self, debug=False):
        """Odoo's visible menus (cached per group set) minus the apps this user is not
        ticked for. The per-user filter runs on top of the cache, so ticking or
        unticking an app takes effect on the user's next page load."""
        ids = super()._visible_menu_ids(debug)
        allowed = self.env["res.users"]._jin_allowed_app_ids(self.env.uid)
        if allowed is None:
            return ids
        menus = self.sudo().browse(ids)
        return frozenset(
            m.id
            for m in menus
            if m.parent_path and int(m.parent_path.split("/")[0]) in allowed
        )

    @api.model
    def _jin_action_allowed(self, action_ref, uid):
        """False when the action is opened only by menus of apps the user may not
        use. Actions without a menu (buttons, wizards) are always allowed."""
        allowed = self.env["res.users"]._jin_allowed_app_ids(uid)
        if allowed is None:
            return True
        # full_list: Odoo's menu search otherwise drops the menus the user cannot
        # see (even with sudo), and the hidden app's menus would never be found
        menus = (
            self.sudo()
            .with_context(active_test=False, **{"ir.ui.menu.full_list": True})
            .search([("action", "=", action_ref)])
        )
        if not menus:
            return True
        return any(
            m.parent_path and int(m.parent_path.split("/")[0]) in allowed for m in menus
        )
