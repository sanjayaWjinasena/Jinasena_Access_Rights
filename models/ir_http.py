"""Developer mode only for users in "Developer Mode Allowed"."""

from odoo import models
from odoo.http import request

DEVELOPER_GROUP = "Jinasena_Access_Rights.group_developer_mode"


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _handle_debug(cls):
        """Odoo turns developer mode on from ?debug= (web's ir.http, on every request,
        after authentication). Switch it off again for logged-in users who are not
        allowed to use it. Checked on every request, not only when ?debug= is in the
        URL, so a debug flag set earlier (e.g. on the login page) does not survive the
        login either."""
        super()._handle_debug()
        if (
            request.session.debug
            and request.session.uid
            and not cls._jin_debug_allowed()
        ):
            request.session.debug = ""

    @classmethod
    def _jin_debug_allowed(cls):
        user = request.env.user
        if user._is_superuser():
            return True
        try:
            return user.has_group(DEVELOPER_GROUP)
        except ValueError:
            # group not loaded yet (module being installed): do not lock anybody out
            return True
