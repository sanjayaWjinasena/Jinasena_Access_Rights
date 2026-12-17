from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestRepairSides(TransactionCase):
    """The centre (Return Receipt Location) and the factory (the company's Factory
    Repair Location) each see the repair ticket and click their own stage buttons."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        company = cls.env.company
        Warehouse = cls.env["stock.warehouse"]
        cls.wh_centre = Warehouse.create({"name": "RS Test Centre", "code": "RSC"})
        cls.wh_factory = Warehouse.create({"name": "RS Test Factory", "code": "RSF"})
        cls.env["ir.config_parameter"].sudo().set_param(
            f"fix_repair.factory_repair_location.{company.id}",
            str(cls.wh_factory.lot_stock_id.id),
        )
        restricted = cls.env.ref("Jinasena_Access_Rights.group_location_restricted")
        helpdesk_user = cls.env.ref("helpdesk.group_helpdesk_user")
        Users = cls.env["res.users"].with_context(no_reset_password=True)

        def user(login, groups, location=None):
            new = Users.create(
                {
                    "name": login,
                    "login": login,
                    "company_id": company.id,
                    "company_ids": [(6, 0, company.ids)],
                    "groups_id": [(6, 0, [g.id for g in groups])],
                }
            )
            if location:
                new.jin_stock_location_ids = location
            return new

        cls.centre_user = user(
            "rs_centre", [helpdesk_user, restricted], cls.wh_centre.lot_stock_id
        )
        cls.factory_user = user(
            "rs_factory", [helpdesk_user, restricted], cls.wh_factory.lot_stock_id
        )
        cls.free_user = user("rs_free", [helpdesk_user])
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "RS factory repair",
                "job_location": "Factory Repair",
                "return_receipt_location": cls.wh_centre.lot_stock_id.id,
            }
        )

    def _sees(self, user):
        return bool(
            self.env["helpdesk.ticket"]
            .with_user(user)
            .search_count([("id", "=", self.ticket.id)])
        )

    def _sides(self, user):
        ticket = self.ticket.with_user(user)
        return ticket.jin_can_centre_steps, ticket.jin_can_factory_steps

    def test_factory_sees_the_ticket_once_sent(self):
        self.assertTrue(self._sees(self.centre_user))
        self.assertFalse(self._sees(self.factory_user))
        self.ticket.s_shipped_date = "2026-12-16 10:00:00"
        self.assertTrue(self._sees(self.factory_user))
        self.assertTrue(self._sees(self.centre_user))

    def test_centre_repair_stays_with_the_centre(self):
        self.ticket.write(
            {"job_location": "Centre Repair", "s_shipped_date": "2026-12-16 10:00:00"}
        )
        self.assertFalse(self._sees(self.factory_user))

    def test_each_side_its_own_buttons(self):
        self.assertEqual(self._sides(self.centre_user), (True, False))
        self.assertEqual(self._sides(self.factory_user), (False, True))
        # not restricted to assigned locations: every button
        self.assertEqual(self._sides(self.free_user), (True, True))

    def test_server_refuses_the_other_side(self):
        ticket = self.ticket.with_user(self.centre_user)
        with self.assertRaises(UserError):
            ticket.action_received_at_factory()
        with self.assertRaises(UserError):
            ticket.action_send_to_sales_centre()
        self.ticket.s_shipped_date = "2026-12-16 10:00:00"
        ticket = self.ticket.with_user(self.factory_user)
        with self.assertRaises(UserError):
            ticket.action_send_to_factory()
        with self.assertRaises(UserError):
            ticket.action_received_at_sales_centre()

    def test_buttons_hidden_for_the_other_side(self):
        arch = etree.fromstring(
            self.env["helpdesk.ticket"].get_view(view_type="form")["arch"]
        )
        expected = {
            "action_send_to_factory": "jin_can_centre_steps",
            "action_received_at_factory": "jin_can_factory_steps",
            "action_send_to_sales_centre": "jin_can_factory_steps",
            "action_received_at_sales_centre": "jin_can_centre_steps",
        }
        for name, field in expected.items():
            for btn in arch.xpath(f"//button[@name='{name}']"):
                self.assertTrue(
                    btn.get("invisible", "").startswith(f"not {field}"), name
                )
