"""Block the screens of apps the user is not allowed to open (Apps Access)."""

from odoo import _, http
from odoo.exceptions import AccessError
from odoo.http import request

from odoo.addons.web.controllers.action import Action


class JinasenaAction(Action):
    @http.route()
    def load(self, action_id, additional_context=None):
        value = super().load(action_id, additional_context=additional_context)
        if value and value.get("id") and value.get("type"):
            ref = f"{value['type']},{value['id']}"
            if not request.env["ir.ui.menu"]._jin_action_allowed(ref, request.env.uid):
                raise AccessError(_("You are not allowed to open this app."))
        return value
