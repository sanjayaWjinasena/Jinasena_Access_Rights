"""(i) on the user form: res.users.fields_get sends the plain-text explanation."""

from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestGroupInfo(TransactionCase):
    def test_tick_and_dropdown_get_their_text(self):
        fields = self.env["res.users"].fields_get(attributes=["string", "jin_info"])
        tick = self.env.ref("Jinasena_Access_Rights.group_location_restricted")
        self.assertIn("Assigned Locations", fields[f"in_group_{tick.id}"]["jin_info"])
        viewer = self.env.ref("stock.group_stock_user")
        dropdown = next(
            d
            for name, d in fields.items()
            if name.startswith("sel_groups_") and str(viewer.id) in name.split("_")
        )
        self.assertIn("Viewer:", dropdown["jin_info"])
        self.assertIn("Operator:", dropdown["jin_info"])
        self.assertIn("jin_info", fields["jin_stock_location_ids"])

    def test_not_sent_when_not_asked(self):
        fields = self.env["res.users"].fields_get(attributes=["string"])
        tick = self.env.ref("Jinasena_Access_Rights.group_location_restricted")
        self.assertNotIn("jin_info", fields[f"in_group_{tick.id}"])
