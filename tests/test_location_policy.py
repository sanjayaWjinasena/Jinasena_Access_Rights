from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestLocationPolicy(TransactionCase):
    """Sending / requesting documents of users restricted to their locations."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        company = cls.env.company
        Warehouse = cls.env["stock.warehouse"]
        cls.wh_a = Warehouse.create({"name": "LP Test A", "code": "LPA"})
        cls.wh_b = Warehouse.create({"name": "LP Test B", "code": "LPB"})
        cls.shelf_a = cls.env["stock.location"].create(
            {"name": "LP Shelf", "location_id": cls.wh_a.lot_stock_id.id}
        )
        cls.vendors = cls.env.ref("stock.stock_location_suppliers")
        cls.partner = cls.env["res.partner"].create({"name": "LP Customer"})
        Users = cls.env["res.users"].with_context(no_reset_password=True)

        def user(login, groups):
            return Users.create(
                {
                    "name": login,
                    "login": login,
                    "company_id": company.id,
                    "company_ids": [(6, 0, company.ids)],
                    "groups_id": [(6, 0, [cls.env.ref(g).id for g in groups])],
                }
            )

        cls.user_a = user(
            "lp_user_a",
            [
                "Jinasena_Access_Rights.group_stock_operator",
                "sales_team.group_sale_salesman",
                "Jinasena_Access_Rights.group_location_restricted",
            ],
        )
        cls.user_a.jin_stock_location_ids = cls.wh_a.lot_stock_id
        cls.free_user = user("lp_free", ["Jinasena_Access_Rights.group_stock_operator"])

    def _form(self, model, user):
        """`model` as the user entering it in a form (as web_save / onchange set)."""
        return (
            self.env[model]
            .with_user(user)
            .with_context(jin_location_policy_model=model)
        )

    def _transfer(self, user, src, dest, picking_type):
        return self._form("stock.picking", user).create(
            {
                "picking_type_id": picking_type.id,
                "location_id": src.id,
                "location_dest_id": dest.id,
            }
        )

    def test_internal_transfer_to_another_warehouse_is_refused(self):
        with self.assertRaises(ValidationError):
            self._transfer(
                self.user_a,
                self.wh_a.lot_stock_id,
                self.wh_b.lot_stock_id,
                self.wh_a.int_type_id,
            )
        # within the own locations (and their sub-locations) it is fine
        picking = self._transfer(
            self.user_a, self.wh_a.lot_stock_id, self.shelf_a, self.wh_a.int_type_id
        )
        self.assertEqual(picking.sudo().location_dest_id, self.shelf_a)

    def test_receipt_from_vendor_is_accepted(self):
        picking = self._transfer(
            self.user_a, self.vendors, self.wh_a.lot_stock_id, self.wh_a.in_type_id
        )
        self.assertEqual(picking.sudo().location_id, self.vendors)
        with self.assertRaises(ValidationError):  # receiving into another warehouse
            self._transfer(
                self.user_a, self.vendors, self.wh_b.lot_stock_id, self.wh_b.in_type_id
            )

    def test_form_save_is_checked(self):
        # web_save (the form's Save) sets the form flag itself
        vals = {
            "picking_type_id": self.wh_a.int_type_id.id,
            "location_id": self.wh_a.lot_stock_id.id,
            "location_dest_id": self.wh_b.lot_stock_id.id,
        }
        with self.assertRaises(ValidationError):
            self.env["stock.picking"].with_user(self.user_a).web_save(vals, {})

    def test_documents_made_by_code_are_not_checked(self):
        # e.g. a repair ticket moving the item to the factory: a supporting document
        picking = (
            self.env["stock.picking"]
            .with_user(self.user_a)
            .create(
                {
                    "picking_type_id": self.wh_a.int_type_id.id,
                    "location_id": self.wh_a.lot_stock_id.id,
                    "location_dest_id": self.wh_b.lot_stock_id.id,
                }
            )
        )
        self.assertEqual(picking.sudo().location_dest_id, self.wh_b.lot_stock_id)

    def test_defaults_come_from_the_assigned_location(self):
        values = self._form("stock.scrap", self.user_a).default_get(["location_id"])
        self.assertEqual(values.get("location_id"), self.wh_a.lot_stock_id.id)

    def test_sale_order_warehouse_is_corrected(self):
        # the user's own Default Warehouse points elsewhere: the order still gets theirs
        self.user_a.with_company(self.env.company).property_warehouse_id = self.wh_b
        order = self._form("sale.order", self.user_a).create(
            {"partner_id": self.partner.id}
        )
        self.assertEqual(order.sudo().warehouse_id, self.wh_a)

    def test_manufacturing_order_gets_the_users_operation_type(self):
        # Odoo computes the operation type as superuser (BoM's / company's first):
        # a restricted user gets their own warehouse's Manufacturing type instead
        for warehouse in self.wh_a | self.wh_b:
            warehouse.manu_type_id.active = True
        product = self.env["product.product"].create(
            {"name": "LP Built", "type": "product"}
        )
        bom = self.env["mrp.bom"].create(
            {
                "product_tmpl_id": product.product_tmpl_id.id,
                "picking_type_id": self.wh_b.manu_type_id.id,
            }
        )
        production = (
            self.env["mrp.production"]
            .with_user(self.user_a)
            .new({"product_id": product.id, "bom_id": bom.id})
        )
        self.assertEqual(production.picking_type_id, self.wh_a.manu_type_id)
        unrestricted = (
            self.env["mrp.production"]
            .with_user(self.free_user)
            .new({"product_id": product.id, "bom_id": bom.id})
        )
        self.assertEqual(unrestricted.picking_type_id, self.wh_b.manu_type_id)

    def test_new_manufacturing_order_starts_empty_then_follows_the_bom(self):
        for warehouse in self.wh_a | self.wh_b:
            warehouse.manu_type_id.active = True
        product = self.env["product.product"].create(
            {"name": "LP Built 2", "type": "product"}
        )
        self.env["mrp.bom"].create(
            {
                "product_tmpl_id": product.product_tmpl_id.id,
                "picking_type_id": self.wh_b.manu_type_id.id,
            }
        )
        form = self._form("mrp.production", self.free_user)
        production = form.new({})
        self.assertFalse(production.picking_type_id)
        self.assertFalse(production.location_src_id)
        production.product_id = product
        self.assertEqual(production.picking_type_id, self.wh_b.manu_type_id)
        self.assertEqual(production.location_src_id, self.wh_b.lot_stock_id)

    def test_restricted_user_sees_only_products_made_in_their_warehouse(self):
        for warehouse in self.wh_a | self.wh_b:
            warehouse.manu_type_id.active = True
        Product = self.env["product.product"]
        made_a, made_b, no_bom = (
            Product.create({"name": name, "type": "product"})
            for name in ("LP Made A", "LP Made B", "LP No BoM")
        )
        for product, warehouse in ((made_a, self.wh_a), (made_b, self.wh_b)):
            self.env["mrp.bom"].create(
                {
                    "product_tmpl_id": product.product_tmpl_id.id,
                    "picking_type_id": warehouse.manu_type_id.id,
                }
            )
        ours = made_a | made_b | no_bom
        domain = [("id", "in", ours.ids), ("jin_manufacturable", "=", True)]
        self.assertEqual(Product.with_user(self.user_a).search(domain), made_a)
        self.assertEqual(
            Product.with_user(self.free_user).search(domain), made_a | made_b
        )

    def test_only_products_with_a_manufacturing_bom_are_offered(self):
        Product = self.env["product.product"]
        made, kit, no_bom = (
            Product.create({"name": name, "type": "product"})
            for name in ("LP Made", "LP Kit", "LP Nothing")
        )
        attribute = self.env["product.attribute"].create(
            {
                "name": "LP Size",
                "value_ids": [(0, 0, {"name": "S"}), (0, 0, {"name": "L"})],
            }
        )
        template = self.env["product.template"].create(
            {
                "name": "LP Variants",
                "type": "product",
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [(6, 0, attribute.value_ids.ids)],
                        },
                    )
                ],
            }
        )
        variant_1, variant_2 = template.product_variant_ids
        Bom = self.env["mrp.bom"]
        Bom.create({"product_tmpl_id": made.product_tmpl_id.id})
        Bom.create({"product_tmpl_id": kit.product_tmpl_id.id, "type": "phantom"})
        Bom.create({"product_tmpl_id": template.id, "product_id": variant_2.id})
        ours = made | kit | no_bom | template.product_variant_ids
        domain = [("id", "in", ours.ids), ("jin_manufacturable", "=", True)]
        for user in self.free_user | self.user_a:
            self.assertEqual(
                Product.with_user(user).search(domain), made | variant_2, user.login
            )
        self.assertTrue(made.with_user(self.free_user).jin_manufacturable)
        self.assertTrue(variant_2.with_user(self.free_user).jin_manufacturable)
        for product in kit | no_bom | variant_1:
            self.assertFalse(
                product.with_user(self.free_user).jin_manufacturable, product.name
            )

    def test_restricted_user_new_manufacturing_order_starts_empty(self):
        values = self._form("mrp.production", self.user_a).default_get(
            ["picking_type_id", "location_src_id", "location_dest_id"]
        )
        self.assertFalse(values.get("picking_type_id"))
        self.assertFalse(values.get("location_src_id"))

    def test_unrestricted_users_are_not_checked(self):
        picking = self._transfer(
            self.free_user,
            self.wh_a.lot_stock_id,
            self.wh_b.lot_stock_id,
            self.wh_a.int_type_id,
        )
        self.assertEqual(picking.location_dest_id, self.wh_b.lot_stock_id)
