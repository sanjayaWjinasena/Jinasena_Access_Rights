"""Inventory roles: Viewer reads, Operator does the stock work, Administrator includes
Operator; sales and manufacturing users create procurement groups."""

from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryRoles(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env["res.users"].with_context(no_reset_password=True)

        def user(login, groups):
            return Users.create(
                {
                    "name": login,
                    "login": login,
                    "groups_id": [(6, 0, [cls.env.ref(g).id for g in groups])],
                }
            )

        cls.viewer = user("ir_viewer", ["stock.group_stock_user"])
        cls.operator = user(
            "ir_operator", ["Jinasena_Access_Rights.group_stock_operator"]
        )
        cls.admin = user("ir_admin", ["stock.group_stock_manager"])
        cls.salesman = user("ir_salesman", ["sales_team.group_sale_salesman"])
        cls.mrp_user = user("ir_mrp_user", ["mrp.group_mrp_user"])

    def _can(self, user, model, operation):
        return (
            self.env[model]
            .with_user(user)
            .check_access_rights(operation, raise_exception=False)
        )

    def test_inventory_dropdown_is_viewer_operator_administrator(self):
        viewer = self.env.ref("stock.group_stock_user")
        operator = self.env.ref("Jinasena_Access_Rights.group_stock_operator")
        admin = self.env.ref("stock.group_stock_manager")
        self.assertEqual(viewer.name, "Viewer")
        self.assertEqual(operator.category_id, viewer.category_id)
        self.assertIn(viewer, operator.implied_ids)
        self.assertIn(operator, admin.implied_ids)
        self.assertTrue(
            self.admin.has_group("Jinasena_Access_Rights.group_stock_operator")
        )

    def test_viewer_reads_only(self):
        for model in ("stock.picking", "stock.move", "stock.quant", "repair.order"):
            self.assertTrue(self._can(self.viewer, model, "read"), model)
            self.assertFalse(self._can(self.viewer, model, "write"), model)
        self.assertFalse(self._can(self.viewer, "stock.picking", "create"))

    def test_operator_does_the_stock_work(self):
        models = (
            "stock.picking",
            "stock.move",
            "stock.move.line",
            "stock.scrap",
            "stock.lot",
            "repair.order",
            "stock.return.picking",
            "stock.backorder.confirmation",
            "procurement.group",
        )
        for model in models:
            self.assertTrue(self._can(self.operator, model, "create"), model)
            self.assertTrue(self._can(self.operator, model, "write"), model)
        self.assertTrue(self._can(self.operator, "stock.quant", "write"))

    def test_confirming_orders_creates_procurement_groups(self):
        for user in (self.salesman, self.mrp_user, self.admin):
            self.assertTrue(self._can(user, "procurement.group", "create"), user.login)
        self.assertFalse(self._can(self.viewer, "procurement.group", "create"))
