"""Manufacturing orders: the operation type comes from the user's own warehouse.

Odoo fills a new MO's operation type before a product is chosen with the company's
first Manufacturing type in list order (then the BoM's type once a BoM is chosen), as a
stored compute, i.e. as superuser, ignoring who the user is:

- a user restricted to assigned locations got e.g. "JM-EK: Manufacturing" of a
  warehouse they may not use, and adding a component then failed with an access error
  on that warehouse. They make MOs for their own location, so an operation type of
  another warehouse is replaced by their own one (their Default Warehouse's when it is
  one of theirs, else their first warehouse with one; empty when none: they pick);
- any other user starts a new MO from their Default Warehouse's Manufacturing type
  (user form, Inventory > Default Warehouse) instead of the first in the list; the
  BoM's type and a type they chose stay as Odoo sets them.
"""

from odoo import api, models


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    @api.depends("company_id", "bom_id")
    def _compute_picking_type_id(self):
        res = super()._compute_picking_type_id()
        user = self.env.user  # the real user, also when computed as superuser
        restricted = not user._jin_location_unrestricted()
        allowed = user.jin_allowed_warehouse_ids if restricted else None
        for production in self:
            default_wh = user.with_company(production.company_id).property_warehouse_id
            if restricted:
                warehouse = production.picking_type_id.sudo().warehouse_id
                if warehouse and warehouse in allowed:
                    continue
                preferred = default_wh if default_wh in allowed else allowed
                production.picking_type_id = production._jin_manufacturing_type(
                    preferred
                ) or production._jin_manufacturing_type(allowed)
            elif (
                default_wh
                and not production._origin
                and not production.bom_id
                and not self.env.context.get("default_picking_type_id")
            ):
                own = production._jin_manufacturing_type(default_wh)
                if own:
                    production.picking_type_id = own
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
