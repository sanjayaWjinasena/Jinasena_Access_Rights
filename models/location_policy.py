"""Location policy for users restricted to their assigned locations.

For users with "Restricted to Assigned Locations" (res.users.jin_location_restricted:
ticked and neither an Inventory nor a Settings administrator), every document that
SENDS items takes its sending location / warehouse from the user's assigned locations,
and every document that REQUESTS or RECEIVES items takes its requesting / receiving
location the same way:

- default: an empty field gets the user's location (first assigned location, its
  warehouse, or that warehouse's operation type of the right kind);
- auto-correct: a value Odoo computed by itself (not given by the user) that is not the
  user's is replaced by the user's default;
- block: a value the user chose that is not the user's is refused.

"The user's": an internal location among the assigned locations (or below them);
non-internal locations (vendors, customers, transit / Intransit, virtual) are always
accepted. A warehouse of those locations. An operation type of those warehouses (or one
without warehouse).

Only what the user enters is checked: a document saved from its form (web_save, with
the defaults / onchanges of that form) or imported (load). Documents that code creates
or changes - from a supporting document (a repair ticket's transfers, an automation
filling the supplying warehouse, ...) - are not checked: the user may record those
whatever the warehouse. The form flag (POLICY_CTX) names the one model being saved,
so records that code creates on the way are not checked either. Code running as
superuser / sudo is never checked. Cross-warehouse moves are requested through Internal
Transfer Requests. The fields are listed in RULES; a model or field not installed is
skipped.
"""

from odoo import _, api, models
from odoo.exceptions import ValidationError

# context key set by the form save / onchange / import: the model the user is entering
POLICY_CTX = "jin_location_policy_model"

# model -> ((field, kind, picking type code for the default), ...)
#   kind: "location" | "warehouse" | "picking_type"
RULES = {
    # sending
    "sale.order": (("warehouse_id", "warehouse", None),),
    # sale.order.line.sales_warehouse_id is not listed: a BugFix-Sales automation
    # sets it to the supplying warehouse (stock information), which may be another one.
    "stock.picking": (
        ("picking_type_id", "picking_type", None),
        ("location_id", "location", None),
        ("location_dest_id", "location", None),
    ),
    "mrp.production": (
        ("picking_type_id", "picking_type", "mrp_operation"),
        ("location_src_id", "location", None),
        ("location_dest_id", "location", None),
        ("finished_product_location", "location", None),
    ),
    "mrp.unbuild": (
        ("location_id", "location", None),
        ("location_dest_id", "location", None),
    ),
    "stock.scrap": (("location_id", "location", None),),
    "repair.order": (
        ("picking_type_id", "picking_type", "repair_operation"),
        ("location_id", "location", None),
        ("recycle_location_id", "location", None),
    ),
    "mrp.production.schedule": (("warehouse_id", "warehouse", None),),
    # requesting / receiving
    "jin.transfer.order": (("location_dest_id", "location", None),),
    "stock.return.picking": (("location_id", "location", None),),
    "helpdesk.ticket": (("return_receipt_location", "location", None),),
    "material_request": (
        ("warehouse", "location", None),
        ("many2one_field_W3qKf", "warehouse", None),
    ),
    "purchase.order": (("picking_type_id", "picking_type", "incoming"),),
    "purchase.requisition": (
        ("picking_type_id", "picking_type", "incoming"),
        ("warehouse_id", "warehouse", None),
    ),
    "purchase_request": (("warehouse", "picking_type", "incoming"),),
    "purchase_request_cas": (("warehouse_1", "picking_type", "incoming"),),
    "pr_non_inventory": (("warehouse", "picking_type", "incoming"),),
    "po_non_inventory": (("warehouse", "picking_type", "incoming"),),
    "approval.product.line": (("warehouse_id", "warehouse", None),),
    "product.replenish": (("warehouse_id", "warehouse", None),),
}


class Base(models.AbstractModel):
    _inherit = "base"

    # -- who / what is allowed -------------------------------------------------

    def _jin_policy_rules(self):
        """(field, kind, code) of this model that are installed; empty if not ruled."""
        rules = RULES.get(self._name)
        if not rules:
            return ()
        return tuple(r for r in rules if r[0] in self._fields)

    def _jin_policy_scope(self):
        """(allowed location ids, allowed warehouse ids) when the policy applies: the
        current user is entering this model in a form or an import and is restricted
        to assigned locations. Else None."""
        if self.env.su or self.env.context.get(POLICY_CTX) != self._name:
            return None
        user = self.env.user
        if not user.jin_location_restricted:
            return None
        return set(user.jin_allowed_location_ids.ids), set(
            user.jin_allowed_warehouse_ids.ids
        )

    @staticmethod
    def _jin_policy_ok(kind, value, locations, warehouses):
        if not value:
            return True
        if kind == "location":
            return value.usage != "internal" or value.id in locations
        if kind == "warehouse":
            return value.id in warehouses
        # picking_type
        return not value.warehouse_id or value.warehouse_id.id in warehouses

    def _jin_policy_default(self, kind, code):
        """The user's value for a field of this kind (empty recordset if none)."""
        user = self.env.user.sudo()
        own = user.jin_stock_location_ids.filtered(lambda loc: loc.usage == "internal")
        location = own[:1]
        if kind == "location":
            return location
        warehouse = location.warehouse_id
        if kind == "warehouse":
            return warehouse
        if not warehouse:
            return self.env["stock.picking.type"]
        domain = [("warehouse_id", "=", warehouse.id)]
        if code:
            domain.append(("code", "=", code))
        return self.env["stock.picking.type"].sudo().search(domain, limit=1)

    # -- entry points of the user: form (defaults, onchange, save) and import ----

    def _jin_policy_entering(self):
        """This recordset with the form flag set, when the model has rules."""
        if not self._jin_policy_rules():
            return self
        return self.with_context(**{POLICY_CTX: self._name})

    def onchange(self, *args, **kwargs):
        return super(Base, self._jin_policy_entering()).onchange(*args, **kwargs)

    def web_save(self, *args, **kwargs):
        return super(Base, self._jin_policy_entering()).web_save(*args, **kwargs)

    @api.model
    def load(self, fields, data):
        return super(Base, self._jin_policy_entering()).load(fields, data)

    # -- default / auto-correct / block ----------------------------------------

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        rules = self._jin_policy_rules()
        if not rules or self._jin_policy_scope() is None:
            return values
        for fname, kind, code in rules:
            if fname in fields_list and not values.get(fname):
                default = self._jin_policy_default(kind, code)
                if default:
                    values[fname] = default.id
        return values

    def _jin_policy_enforce(self, given):
        """Auto-correct values Odoo set by itself (field not in ``given``), refuse
        values the user gave that are not the user's."""
        rules = self._jin_policy_rules()
        if not rules or not self:
            return
        scope = self._jin_policy_scope()
        if scope is None:
            return
        locations, warehouses = scope
        for record in self.sudo():
            for fname, kind, code in rules:
                value = record[fname]
                if self._jin_policy_ok(kind, value, locations, warehouses):
                    continue
                if fname not in given:
                    default = self._jin_policy_default(kind, code)
                    if default:
                        record[fname] = default
                        continue
                raise ValidationError(
                    _(
                        "%(field)s: %(value)s is not one of your locations. You can "
                        "only send from or request to the locations assigned to you "
                        "(Locations Access); request stock from another warehouse "
                        "with an Internal Transfer Request.",
                        field=record._fields[fname].get_description(self.env)["string"],
                        value=value.display_name,
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if self.env.context.get(POLICY_CTX) == self._name:
            given = set().union(*(v.keys() for v in vals_list)) if vals_list else set()
            records._jin_policy_enforce(given)
        return records

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get(POLICY_CTX) == self._name:
            rules = self._jin_policy_rules()
            if rules and {r[0] for r in rules} & set(vals):
                self._jin_policy_enforce(set(vals))
        return res
