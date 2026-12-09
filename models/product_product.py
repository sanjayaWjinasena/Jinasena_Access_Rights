"""Products a user may manufacture: used to limit the product list of a new MO."""

from odoo import _, fields, models
from odoo.exceptions import UserError


class ProductProduct(models.Model):
    _inherit = "product.product"

    jin_manufacturable = fields.Boolean(
        string="Manufacturable Here",
        compute="_compute_jin_manufacturable",
        search="_search_jin_manufacturable",
        help="For a user ticked 'Restricted to Assigned Locations': the product has a "
        "bill of materials whose operation type belongs to one of the user's "
        "warehouses (or has no operation type). True for every product for other "
        "users.",
    )

    def _jin_manufacturable_domain(self):
        """Domain of the products the current user may manufacture (None = all)."""
        user = self.env.user
        if user._jin_location_unrestricted():
            return None
        warehouses = user.jin_allowed_warehouse_ids
        boms = (
            self.env["mrp.bom"]
            .sudo()
            .search(
                [
                    ("type", "=", "normal"),
                    ("company_id", "in", self.env.companies.ids + [False]),
                    "|",
                    ("picking_type_id", "=", False),
                    ("picking_type_id.warehouse_id", "in", warehouses.ids),
                ]
            )
        )
        templates = boms.filtered(lambda b: not b.product_id).product_tmpl_id
        variants = boms.product_id
        return [
            "|",
            ("product_tmpl_id", "in", templates.ids),
            ("id", "in", variants.ids),
        ]

    def _compute_jin_manufacturable(self):
        domain = self._jin_manufacturable_domain()
        allowed = (
            self if domain is None else self.search([("id", "in", self.ids)] + domain)
        )
        for product in self:
            product.jin_manufacturable = product in allowed

    def _search_jin_manufacturable(self, operator, value):
        if operator not in ("=", "!="):
            raise UserError(_("Operation not supported"))
        wanted = (operator == "=") == bool(value)
        domain = self._jin_manufacturable_domain()
        if domain is None:
            return [] if wanted else [("id", "=", False)]
        return domain if wanted else ["!"] + domain
