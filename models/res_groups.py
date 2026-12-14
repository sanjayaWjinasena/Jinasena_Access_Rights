"""Plain-text explanation of each access right, shown as (i) on the user form."""

from odoo import api, models, tools

from .group_info import GROUP_INFO


class ResGroups(models.Model):
    _inherit = "res.groups"

    @api.model
    @tools.ormcache()
    def _jin_group_info(self):
        """{group id: explanation} for the groups of group_info.GROUP_INFO that exist
        in this database (a group of a module not installed is skipped)."""
        data = self.env["ir.model.data"]
        info = {}
        for xmlid, text in GROUP_INFO.items():
            group_id = data._xmlid_to_res_id(xmlid, raise_if_not_found=False)
            if group_id:
                info[group_id] = text
        return info
