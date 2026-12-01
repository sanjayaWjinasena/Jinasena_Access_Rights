"""Location access: keep the per-user record rules in step with location changes."""

from odoo import api, models

# fields that change which locations a restricted user may see
RULE_FIELDS = {"users_stock_location", "location_id", "usage", "active"}


class StockLocation(models.Model):
    _inherit = "stock.location"

    # ir.rule._compute_domain is cached per user; the rules of location_rules.xml
    # depend on which locations a user is assigned to and on the location tree, so
    # any change to those must drop the cache.

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self.env.registry.clear_cache()
        return records

    def write(self, vals):
        res = super().write(vals)
        if RULE_FIELDS & set(vals):
            self.env.registry.clear_cache()
        return res

    def unlink(self):
        res = super().unlink()
        self.env.registry.clear_cache()
        return res
