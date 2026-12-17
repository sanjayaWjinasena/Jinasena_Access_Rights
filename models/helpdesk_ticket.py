"""Repair tickets: the centre and the factory each click their own stage buttons.

The centre of a ticket is its Return Receipt Location (where the customer's item was
received); the factory is the company's Factory Repair Location (Settings > Fix
Repair). A user restricted to assigned locations may click

- Send to Factory and Received at Sales Centre only when the centre is theirs,
- Received at Factory and Send to Sales Centre only when the factory is theirs.

Users not restricted to assigned locations may click all of them. The buttons are
hidden for the other side, and the server refuses them as well (the same steps also
run from the RR server actions)."""

from odoo import _, api, fields, models
from odoo.exceptions import UserError

CENTRE = "centre"
FACTORY = "factory"

# button / method -> the side that may run it
STEP_SIDES = {
    "action_send_to_factory": CENTRE,
    "action_received_at_factory": FACTORY,
    "action_send_to_sales_centre": FACTORY,
    "action_received_at_sales_centre": CENTRE,
}
SIDE_FIELDS = {CENTRE: "jin_can_centre_steps", FACTORY: "jin_can_factory_steps"}


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    jin_can_centre_steps = fields.Boolean(
        compute="_compute_jin_repair_sides",
        help="The current user may click the centre's buttons (Send to Factory, "
        "Received at Sales Centre): not restricted to assigned locations, or the "
        "Return Receipt Location is theirs.",
    )
    jin_can_factory_steps = fields.Boolean(
        compute="_compute_jin_repair_sides",
        help="The current user may click the factory's buttons (Received at Factory, "
        "Send to Sales Centre): not restricted to assigned locations, or the "
        "company's Factory Repair Location is theirs.",
    )

    @api.depends("return_receipt_location", "company_id")
    @api.depends_context("uid")
    def _compute_jin_repair_sides(self):
        user = self.env.user
        unrestricted = user._jin_location_unrestricted()
        allowed = set() if unrestricted else set(user.jin_allowed_location_ids.ids)
        for ticket in self:
            ticket.jin_can_centre_steps = (
                unrestricted or ticket.return_receipt_location.id in allowed
            )
            ticket.jin_can_factory_steps = (
                unrestricted or ticket._get_factory_repair_location().id in allowed
            )

    def _jin_check_repair_side(self, side, step):
        """Refuse a stage step the current user's side may not do."""
        field = SIDE_FIELDS[side]
        for ticket in self:
            if ticket[field]:
                continue
            if side == CENTRE:
                place = ticket.return_receipt_location
            else:
                place = ticket._get_factory_repair_location()
            place = place.sudo().warehouse_id or place.sudo()
            raise UserError(
                _(
                    "%(step)s on %(ticket)s is done by the users of %(place)s "
                    "(the %(side)s of this repair).",
                    step=step,
                    ticket=ticket.display_name,
                    place=place.display_name or _("(not set)"),
                    side=_("centre") if side == CENTRE else _("factory"),
                )
            )

    def action_send_to_factory(self):
        self._jin_check_repair_side(CENTRE, _("Send to Factory"))
        return super().action_send_to_factory()

    def action_received_at_factory(self):
        self._jin_check_repair_side(FACTORY, _("Received at Factory"))
        return super().action_received_at_factory()

    def action_send_to_sales_centre(self):
        self._jin_check_repair_side(FACTORY, _("Send to Sales Centre"))
        return super().action_send_to_sales_centre()

    def action_received_at_sales_centre(self):
        self._jin_check_repair_side(CENTRE, _("Received at Sales Centre"))
        return super().action_received_at_sales_centre()

    # the same steps, run by the RR server actions
    def _repair_studio_send_to_factory(self):
        self._jin_check_repair_side(CENTRE, _("Send to Factory"))
        return super()._repair_studio_send_to_factory()

    def _repair_studio_receive_at_factory(self):
        self._jin_check_repair_side(FACTORY, _("Received at Factory"))
        return super()._repair_studio_receive_at_factory()

    def _repair_studio_send_to_sales_centre(self):
        self._jin_check_repair_side(FACTORY, _("Send to Sales Centre"))
        return super()._repair_studio_send_to_sales_centre()

    def _repair_studio_receive_at_sales_centre(self):
        self._jin_check_repair_side(CENTRE, _("Received at Sales Centre"))
        return super()._repair_studio_receive_at_sales_centre()

    def _get_view(self, view_id=None, view_type="form", **options):
        """Hide each stage button from the other side. Runs after Fix-repair has set
        the buttons' stage conditions, and keeps them."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type != "form":
            return arch, view
        for name, side in STEP_SIDES.items():
            field = SIDE_FIELDS[side]
            buttons = arch.xpath(f"//button[@name='{name}']")
            for btn in buttons:
                existing = btn.get("invisible")
                btn.set(
                    "invisible",
                    f"not {field} or ({existing})" if existing else f"not {field}",
                )
            if buttons and not arch.xpath(f"//field[@name='{field}']"):
                buttons[0].addprevious(
                    arch.makeelement("field", {"name": field, "invisible": "1"})
                )
        return arch, view
