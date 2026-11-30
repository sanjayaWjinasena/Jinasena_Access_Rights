"""Developer mode only for users in "Developer Mode Allowed"."""

import logging

from odoo import models
from odoo.http import request

_logger = logging.getLogger(__name__)

DEVELOPER_GROUP = "Jinasena_Access_Rights.group_developer_mode"


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _handle_debug(cls):
        """Odoo turns developer mode on from ?debug= (web's ir.http, on every request,
        after authentication). Switch it off again for logged-in users who are not
        allowed to use it. Checked on every request, not only when ?debug= is in the
        URL, so a debug flag set earlier (e.g. on the login page) does not survive the
        login either.

        Only requests that run as the session's user are checked: routes with
        auth='none' (assets, some web-client calls) run without a user
        (request.env.uid is None) even though the session holds one, and must not be
        touched. The check never breaks a request: on an unexpected error it is logged
        and developer mode is left as it is."""
        super()._handle_debug()
        session = request.session
        uid = request.env.uid if request.env else None
        if not session.debug or not session.uid or uid != session.uid:
            return
        try:
            if not cls._jin_debug_allowed():
                session.debug = ""
                # an explicit request (?debug=1 in the URL, or Settings > Activate
                # the developer mode) is answered once with the forbidden page
                asked = request.httprequest.args.get("debug")
                if asked and asked.lower() not in ("0", "false"):
                    session["jin_debug_denied"] = True
        except Exception:
            _logger.exception("Jinasena_Access_Rights: developer-mode check failed")

    def session_info(self):
        """Hand the one-time "developer mode denied" flag to the web client."""
        info = super().session_info()
        info["jin_debug_denied"] = bool(request.session.pop("jin_debug_denied", False))
        return info

    @classmethod
    def _jin_debug_allowed(cls):
        user = request.env.user
        if user._is_superuser():
            return True
        if not request.env.ref(DEVELOPER_GROUP, raise_if_not_found=False):
            # group not loaded yet (module being installed): do not lock anybody out
            return True
        return user.has_group(DEVELOPER_GROUP)
