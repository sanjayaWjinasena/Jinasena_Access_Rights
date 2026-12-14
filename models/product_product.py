"""Products a user may manufacture: used to limit the product list of a new MO."""

from odoo import _, fields, models
from odoo.exceptions import UserError


class ProductProduct(models.Model):
    _inherit = "product.product"

    jin_manufacturable = fields.Boolean(
        string="Manufacturable Here",
        compute="_compute_jin_manufacturable",
        search="_search_jin_manufacturable",
        help="The product has an active bill of materials of type 'Manufacture this "
        "product' (kits excluded) in one of the user's companies: a template BoM "
        "covers every variant, a variant BoM only that variant. For a user ticked "
        "'Restricted to Assigned Locations' the BoM's operation type must also "
        "belong to one of the user's warehouses (or be empty).",
    )

    def _jin_manufacturable_domain(self):
        """Domain of the products the current user may manufacture."""
        user = self.env.user
        bom_domain = [
            ("type", "=", "normal"),
            ("company_id", "in", self.env.companies.ids + [False]),
        ]
        if not user._jin_location_unrestricted():
            bom_domain += [
                "|",
                ("picking_type_id", "=", False),
                (
                    "picking_type_id.warehouse_id",
                    "in",
                    user.jin_allowed_warehouse_ids.ids,
                ),
            ]
        boms = self.env["mrp.bom"].sudo().search(bom_domain)
        templates = boms.filtered(lambda b: not b.product_id).product_tmpl_id
        variants = boms.product_id
        return [
            "|",
            ("product_tmpl_id", "in", templates.ids),
            ("id", "in", variants.ids),
        ]

    def _compute_jin_manufacturable(self):
        domain = self._jin_manufacturable_domain()
        allowed = self.search([("id", "in", self.ids)] + domain)
        for product in self:
            product.jin_manufacturable = product in allowed

    def _search_jin_manufacturable(self, operator, value):
        if operator not in ("=", "!="):
            raise UserError(_("Operation not supported"))
        wanted = (operator == "=") == bool(value)
        domain = self._jin_manufacturable_domain()
        return domain if wanted else ["!"] + domain
