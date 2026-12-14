from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestLocationAccess(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        company = cls.env.company
        Warehouse = cls.env["stock.warehouse"]
        cls.wh_a = Warehouse.create({"name": "LA Test A", "code": "LAA"})
        cls.wh_b = Warehouse.create({"name": "LA Test B", "code": "LAB"})
        cls.shelf_a = cls.env["stock.location"].create(
            {"name": "Shelf", "location_id": cls.wh_a.lot_stock_id.id}
        )
        cls.product = cls.env["product.product"].create(
            {"name": "LA Widget", "type": "product"}
        )
        Quant = cls.env["stock.quant"]
        Quant._update_available_quantity(cls.product, cls.wh_a.lot_stock_id, 5)
        Quant._update_available_quantity(cls.product, cls.wh_b.lot_stock_id, 7)

        restricted = cls.env.ref("Jinasena_Access_Rights.group_location_restricted")
        stock_user = cls.env.ref("Jinasena_Access_Rights.group_stock_operator")
        Users = cls.env["res.users"].with_context(no_reset_password=True)

        def user(login, groups):
            return Users.create(
                {
                    "name": login,
                    "login": login,
                    "company_id": company.id,
                    "company_ids": [(6, 0, company.ids)],
                    "groups_id": [(6, 0, [g.id for g in groups])],
                }
            )

        cls.user_a = user("la_user_a", [stock_user, restricted])
        cls.user_none = user("la_user_none", [stock_user, restricted])
        cls.free_user = user("la_free", [stock_user])
        cls.manager = user(
            "la_manager", [cls.env.ref("stock.group_stock_manager"), restricted]
        )
        cls.user_a.jin_stock_location_ids = cls.wh_a.lot_stock_id
        cls.manager.jin_stock_location_ids = cls.wh_a.lot_stock_id

    def _ours(self):
        return self.wh_a.lot_stock_id | self.shelf_a | self.wh_b.lot_stock_id

    def _internal(self, user):
        return (
            self.env["stock.location"]
            .with_user(user)
            .search([("usage", "=", "internal"), ("id", "in", self._ours().ids)])
        )

    def test_assigned_locations_and_sub_locations_only(self):
        self.assertTrue(self.user_a.jin_location_restricted)
        seen = self._internal(self.user_a)
        self.assertIn(self.wh_a.lot_stock_id, seen)
        self.assertIn(self.shelf_a, seen)  # sub-location of an assigned one
        self.assertNotIn(self.wh_b.lot_stock_id, seen)
        # partner / virtual locations stay available
        vendors = self.env.ref("stock.stock_location_suppliers")
        self.assertTrue(
            self.env["stock.location"]
            .with_user(self.user_a)
            .search_count([("id", "=", vendors.id)])
        )
        # name_search (dropdowns) follows the rules too
        names = [
            r[0]
            for r in self.env["stock.location"]
            .with_user(self.user_a)
            .name_search("LAB/", limit=50)
        ]
        self.assertNotIn(self.wh_b.lot_stock_id.id, names)

    def test_no_location_assigned_sees_no_internal_location(self):
        self.assertTrue(self.user_none.jin_location_restricted)
        self.assertFalse(self._internal(self.user_none))

    def test_the_tick_decides_not_the_role(self):
        # not ticked: everything
        self.assertFalse(self.free_user.jin_location_restricted)
        self.assertIn(self.wh_b.lot_stock_id, self._internal(self.free_user))
        # an Inventory Administrator who is ticked is limited like anyone else
        self.assertTrue(self.manager.jin_location_restricted)
        seen = self._internal(self.manager)
        self.assertIn(self.wh_a.lot_stock_id, seen)
        self.assertNotIn(self.wh_b.lot_stock_id, seen)

    def test_stock_levels_and_warehouses_follow_the_locations(self):
        quants = (
            self.env["stock.quant"]
            .with_user(self.user_a)
            .search([("product_id", "=", self.product.id)])
        )
        self.assertEqual(quants.location_id, self.wh_a.lot_stock_id)
        warehouses = (
            self.env["stock.warehouse"]
            .with_user(self.user_a)
            .search([("id", "in", (self.wh_a | self.wh_b).ids)])
        )
        self.assertEqual(warehouses, self.wh_a)
        types = (
            self.env["stock.picking.type"]
            .with_user(self.user_a)
            .search([("warehouse_id", "in", (self.wh_a | self.wh_b).ids)])
        )
        self.assertEqual(types.warehouse_id, self.wh_a)

    def test_transfers_follow_the_locations(self):
        Picking = self.env["stock.picking"]
        out_b = Picking.create(
            {
                "picking_type_id": self.wh_b.out_type_id.id,
                "location_id": self.wh_b.lot_stock_id.id,
                "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            }
        )
        in_a = Picking.create(
            {
                "picking_type_id": self.wh_a.in_type_id.id,
                "location_id": self.env.ref("stock.stock_location_suppliers").id,
                "location_dest_id": self.wh_a.lot_stock_id.id,
            }
        )
        seen = Picking.with_user(self.user_a).search([("id", "in", (out_b | in_a).ids)])
        self.assertEqual(seen, in_a)

    def test_assigning_a_location_takes_effect_at_once(self):
        self.assertNotIn(self.wh_b.lot_stock_id, self._internal(self.user_none))
        self.user_none.jin_stock_location_ids = self.wh_b.lot_stock_id
        self.assertIn(self.wh_b.lot_stock_id, self._internal(self.user_none))
        # from the location side as well (Users (Stock Location))
        self.wh_a.lot_stock_id.write({"users_stock_location": [(4, self.user_none.id)]})
        self.assertIn(self.wh_a.lot_stock_id, self._internal(self.user_none))

    def test_assigned_locations_under_the_tick(self):
        """The user form shows Assigned Locations in the Jinasena Access Rights section,
        right after the "Restricted to Assigned Locations" tick's section."""
        group = self.env.ref("Jinasena_Access_Rights.group_location_restricted")
        arch, _view = self.env["res.users"]._get_view(
            self.env.ref("base.view_users_form").id, "form"
        )
        tick = arch.find(f".//field[@name='in_group_{group.id}']")
        block = arch.find(".//group[@name='jin_locations_access']")
        self.assertIsNotNone(block)
        if tick is None:  # no generated group list in this database
            return
        node = tick.getparent()
        while node is not None and node is not block and node.tag == "group":
            node = node.getnext()
        self.assertIs(node, block)
