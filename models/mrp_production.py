"""Manufacturing orders: the operation type and locations come from the product's BoM.

Odoo fills a new MO's operation type before a product is chosen with the company's
first Manufacturing type in list order, and its components / finished products
locations from that type. That order differs between databases (production starts
with PW-JM, ISO with JM-EK), and it is not where the product is made. So, in the form:

- no product yet: operation type and both locations stay empty;
- product chosen: Odoo finds its BoM (whatever the operation type on the form) and
  takes the BoM's operation type and that type's locations; a product without BoM:
  the user picks the operation type, the locations follow it;
- a user ticked "Restricted to Assigned Locations" makes MOs for their own location:
  an operation type of another warehouse (the BoM's, or Odoo's fallback) is replaced
  by their own warehouse's Manufacturing type (their Default Warehouse's when it is
  one of theirs, else their first; empty when none: they pick). Odoo computes the type
  as superuser, which ignored the location rules: JAM got "JM-EK: Manufacturing" and
  adding a component then failed with an access error on that warehouse.

MOs created by code (procurement, replenishment) keep Odoo's behaviour, except the
restricted-user rule.
"""

from odoo import api, models

from .location_policy import POLICY_CTX


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    def _jin_in_form(self):
        """A user is entering this MO in the form (onchange / save of the form)."""
        return self.env.context.get(POLICY_CTX) == self._name

    @api.model
    def default_get(self, fields_list):
        """No operation type / locations before a product is chosen, also not the
        assigned-location pre-fill of location_policy for restricted users: they
        come from the product's BoM."""
        values = super().default_get(fields_list)
        if (
            self._jin_in_form()
            and not values.get("product_id")
            and not values.get("bom_id")
            and not self.env.context.get("default_picking_type_id")
        ):
            for name in (
                "picking_type_id",
                "location_src_id",
                "location_dest_id",
                "finished_product_location",
            ):
                values.pop(name, None)
        return values

    @api.depends("company_id", "bom_id")
    def _compute_picking_type_id(self):
        res = super()._compute_picking_type_id()
        in_form = self._jin_in_form() and not self.env.context.get(
            "default_picking_type_id"
        )
        user = self.env.user  # the real user, also when computed as superuser
        restricted = not user._jin_location_unrestricted()
        allowed = user.jin_allowed_warehouse_ids if restricted else None
        for production in self:
            if in_form and not production.product_id and not production.bom_id:
                production.picking_type_id = False
                continue
            if not restricted:
                continue
            warehouse = production.picking_type_id.sudo().warehouse_id
            if not warehouse or warehouse in allowed:
                continue
            default_wh = user.with_company(production.company_id).property_warehouse_id
            preferred = default_wh if default_wh in allowed else allowed
            production.picking_type_id = production._jin_manufacturing_type(
                preferred
            ) or production._jin_manufacturing_type(allowed)
        return res

    @api.depends("picking_type_id")
    def _compute_locations(self):
        res = super()._compute_locations()
        if self._jin_in_form():
            for production in self.filtered(lambda p: not p.picking_type_id):
                # no operation type yet: no fallback warehouse's stock location
                production.location_src_id = False
                production.location_dest_id = False
        return res

    def _jin_manufacturing_type(self, warehouses):
        """The first active Manufacturing operation type of these warehouses in this
        MO's company (empty if none)."""
        self.ensure_one()
        if not warehouses:
            return self.env["stock.picking.type"]
        return (
            self.env["stock.picking.type"]
            .sudo()
            .search(
                [
                    ("code", "=", "mrp_operation"),
                    ("warehouse_id", "in", warehouses.ids),
                    ("company_id", "=", self.company_id.id),
                ],
                order="sequence, id",
                limit=1,
            )
        )
