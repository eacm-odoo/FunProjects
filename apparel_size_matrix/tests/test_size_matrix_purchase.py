import json

from odoo import Command
from odoo.tests import tagged

from odoo.addons.product.tests.common import ProductCommon


@tagged("post_install", "-at_install")
class TestSizeMatrixPurchase(ProductCommon):
    _test_user_groups = ("purchase.group_purchase_user",)
    _test_user_name = "Test Purchase User"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def ref(name):
            return cls.env.ref(f"apparel_size_matrix.{name}")

        cls.size_s = ref("product_attribute_value_size_s")
        cls.size_m = ref("product_attribute_value_size_m")
        cls.size_l = ref("product_attribute_value_size_l")
        cls.letter_scale = ref("product_size_scale_letter")
        cls.black = ref("product_attribute_value_color_black")
        cls.polyester = ref("product_attribute_value_composition_polyester")
        cls.elastane = ref("product_attribute_value_composition_elastane")
        cls.vendor = cls.env["res.partner"].create({"name": "Test Vendor"})
        cls.customer = cls.env["res.partner"].create({"name": "Test Customer"})
        cls.shorts = cls.env["product.template"].create({
            "name": "Test Shorts",
            "size_scale_id": cls.letter_scale.id,
            "is_storable": True,
            "list_price": 19.9,
            "supplier_taxes_id": [Command.clear()],
            "seller_ids": [Command.create({"partner_id": cls.vendor.id, "price": 5.2})],
        })
        cls.order = cls.env["purchase.order"].create({
            "partner_id": cls.vendor.id,
            "customer_id": cls.customer.id,
        })

    def _row_change(self, op, compositions=None, **values):
        compositions = self.polyester if compositions is None else compositions
        return {
            "op": op,
            "product_template_id": self.shorts.id,
            "color_id": self.black.id,
            "composition_ids": compositions.ids,
            **values,
        }

    def _quantity_change(self, size, quantity, compositions=None):
        return self._row_change(
            "set_quantity", compositions, size_id=size.id, quantity=quantity,
        )

    def _quantity(self, size, quantity, compositions=None):
        self.order._apply_size_matrix_changes([
            self._quantity_change(size, quantity, compositions),
        ])

    def _assert_purchase_line(self, line, composition_name):
        """Check what the product onchange of a purchase line sets."""
        self.assertEqual(line.uom_id, self.shorts.uom_id)
        self.assertIn(f"Composition: {composition_name}", line.name)
        self.assertTrue(line.date_planned)

    def test_quantity_creates_a_purchase_line(self):
        self._quantity(self.size_s, 12.0)

        line = self.order.order_line
        self.assertEqual(line.product_id.product_tmpl_id, self.shorts)
        self.assertEqual(line.product_qty, 12.0)
        self.assertEqual(line.price_unit, 5.2)
        self._assert_purchase_line(line, "Polyester")

    def test_row_price(self):
        """A price typed for a row goes to its new sizes and survives a new quantity;
        another row keeps the vendor price."""
        self._quantity(self.size_s, 12.0)
        self.order._apply_size_matrix_changes([self._row_change("set_price", price_unit=6.0)])
        self._quantity(self.size_m, 8.0)
        self._quantity(self.size_m, 10.0)
        self._quantity(self.size_s, 5.0, compositions=self.elastane)

        polyester_lines = self.order.order_line.filtered(
            lambda line: "Polyester" in line.name,
        )
        self.assertEqual(polyester_lines.mapped("price_unit"), [6.0, 6.0])
        self._assert_purchase_line(polyester_lines[1], "Polyester")
        elastane_line = self.order.order_line - polyester_lines
        self.assertEqual(elastane_line.price_unit, 5.2)

    def test_onchange(self):
        """In the form, a new size of a row priced by hand is a complete purchase line
        at the price of the row, and the saved order is left untouched."""
        self._quantity(self.size_s, 12.0)
        self.order._apply_size_matrix_changes([self._row_change("set_price", price_unit=6.0)])
        order = self.order.new(origin=self.order)
        order.size_matrix_update = json.dumps([self._quantity_change(self.size_m, 8.0)])
        order._onchange_size_matrix_update()

        new_line = order.order_line.filtered(lambda line: not line._origin)
        self.assertEqual(new_line.price_unit, 6.0)
        self._assert_purchase_line(new_line, "Polyester")
        self.assertEqual(len(self.order.order_line), 1)

    def test_compositions_rewrite_the_description(self):
        self._quantity(self.size_s, 12.0)
        self.order._apply_size_matrix_changes([
            self._row_change("set_compositions", new_composition_ids=self.elastane.ids),
        ])

        self.assertIn("Composition: Elastane", self.order.order_line.name)
        self.assertNotIn("Polyester", self.order.order_line.name)

    def test_customer_codes_follow_the_customer(self):
        """A purchase order shows the codes of the customer it buys for, not the
        vendor's."""
        self.shorts.set_customer_code(self.customer.id, "CU-100")
        self.shorts.set_customer_code(self.vendor.id, "VE-100")
        self._quantity(self.size_s, 12.0)
        self.assertEqual(self.order.size_matrix["styles"][0]["customer_code"], "CU-100")

        self.order.customer_id = False
        self.assertEqual(self.order.size_matrix["styles"][0]["customer_code"], "")

    def test_receipt_and_quantity_zero(self):
        """An RFQ drops a line set to zero; the receipt of a confirmed order has one
        move per size and color, and its lines are kept at zero."""
        self._quantity(self.size_s, 12.0)
        self._quantity(self.size_m, 8.0)
        self._quantity(self.size_m, 0.0)
        self.assertEqual(len(self.order.order_line), 1)

        self._quantity(self.size_m, 8.0)
        self.order.button_confirm()
        self.assertEqual(
            self.order.picking_ids.move_ids.product_id, self.order.order_line.product_id,
        )
        self.assertEqual(len(self.order.order_line.product_id), 2)

        # As in a new request: the lines of the customer quotation are not cached.
        self.env.invalidate_all()
        self._quantity(self.size_m, 0.0)
        self.assertEqual(len(self.order.order_line), 2)
        self.assertEqual(sorted(self.order.order_line.mapped("product_qty")), [0.0, 12.0])

    def test_style_edits_by_a_purchase_user(self):
        ProductTemplate = self.env["product.template"]
        olive = ProductTemplate.size_matrix_create_color("Olive")
        self.assertEqual(olive["display_name"], "Olive")
        self.shorts.size_matrix_write_style({"hs_code": "6204.63"})
        self.assertEqual(self.shorts.hs_code, "6204.63")

    def _render(self, report_ref):
        return self.env["ir.actions.report"]._render_qweb_html(
            report_ref, self.order.ids,
        )[0].decode()

    def test_reports(self):
        """The request for quotation and the purchase order print the styles as a
        matrix, the request without prices, and leave the standard table out while it
        has nothing else to print."""
        self.shorts.set_customer_code(self.customer.id, "CU-100")
        self._quantity(self.size_s, 12.0)
        self._quantity(self.size_m, 8.0)

        report = self.order._get_size_matrix_report()
        self.assertEqual(report["quantity"], 20.0)
        self.assertEqual(report["styles"][0]["customer_code"], "CU-100")

        request_for_quotation = self._render("purchase.report_purchase_quotation")
        self.assertIn('name="size_matrix_table"', request_for_quotation)
        self.assertIn("CU-100", request_for_quotation)
        self.assertNotIn('name="th_price_unit"', request_for_quotation)
        self.assertNotIn('name="th_expected_date"', request_for_quotation)

        purchase_order = self._render("purchase.action_report_purchase_order")
        self.assertIn('name="th_price_unit"', purchase_order)
        self.assertNotIn("o_main_table", purchase_order)

        self.order.order_line = [
            Command.create({"product_id": self.product.id, "product_qty": 3.0}),
        ]
        self.assertIn("o_main_table", self._render("purchase.action_report_purchase_order"))

    # -------------------------------------------------------------------------
    # Quotation of the customer
    # -------------------------------------------------------------------------

    def _customer_quotations(self):
        # The buyer of the tests cannot read sales.
        return self.order.order_line.sudo().sale_order_id

    def test_confirmation_quotes_the_customer(self):
        """Confirming the order quotes its customer, in draft, the same sizes, rows and
        quantities at the sales price, line by line linked to the purchase order."""
        self.shorts.set_customer_code(self.customer.id, "CU-100")
        self.order._apply_size_matrix_changes([
            {
                "op": "set_sizes",
                "product_template_id": self.shorts.id,
                "scale_id": self.letter_scale.id,
                "size_ids": (self.size_s | self.size_m | self.size_l).ids,
            },
            self._quantity_change(self.size_s, 12.0),
            self._quantity_change(self.size_m, 8.0),
            self._quantity_change(self.size_s, 5.0, compositions=self.elastane),
            self._row_change("set_price", price_unit=6.0),
            self._row_change("add_row", compositions=self.polyester | self.elastane),
        ])
        self.order.button_confirm()

        sale_order = self._customer_quotations()
        self.assertRecordValues(sale_order, [{
            "partner_id": self.customer.id,
            "company_id": self.order.company_id.id,
            "state": "draft",
            "origin": self.order.name,
        }])
        self.assertEqual(len(sale_order.order_line), 3)
        for purchase_line in self.order.order_line:
            sale_line = purchase_line.sudo().sale_line_id
            self.assertRecordValues(sale_line, [{
                "order_id": sale_order.id,
                "product_id": purchase_line.product_id.id,
                "product_uom_id": purchase_line.uom_id.id,
                "product_uom_qty": purchase_line.product_qty,
                "price_unit": 19.9,
            }])
            compositions = purchase_line.product_no_variant_attribute_value_ids
            self.assertEqual(sale_line.product_no_variant_attribute_value_ids, compositions)
            self.assertIn(f"Composition: {compositions.name}", sale_line.name)

        purchase_style = self.order.size_matrix["styles"][0]
        sale_style = sale_order.size_matrix["styles"][0]
        self.assertEqual(sale_style["sizes"], purchase_style["sizes"])
        self.assertEqual(sale_style["customer_code"], "CU-100")
        self.assertEqual(len(purchase_style["rows"]), 3)
        self.assertEqual(
            [(row["key"], row["cells"]) for row in sale_style["rows"]],
            [(row["key"], row["cells"]) for row in purchase_style["rows"][:2]],
        )
        self.assertEqual(self.order.sudo().sale_order_count, 1)
        self.assertEqual(sale_order.purchase_order_count, 1)

    def test_quotation_sells_only_goods(self):
        """No quotation without a customer; a section or a product that is not sold
        stays out of it."""
        # Set up by a product manager: a buyer cannot create products.
        hanger = self.env["product.product"].sudo().create({
            "name": "Test Hanger",
            "sale_ok": False,
        })
        self._quantity(self.size_s, 12.0)
        self.order.order_line = [
            Command.create({
                "display_type": "line_section",
                "name": "Extras",
                "product_qty": 0.0,
                "uom_id": False,
                "price_unit": 0.0,
            }),
            Command.create({"product_id": hanger.id, "product_qty": 20.0}),
        ]
        order_without_customer = self.order.copy({"customer_id": False})

        order_without_customer.button_confirm()
        self.assertFalse(order_without_customer.order_line.sale_line_id)

        self.order.button_confirm()
        sale_order = self._customer_quotations()
        self.assertEqual(sale_order.order_line.product_id.product_tmpl_id, self.shorts)
        hanger_line = self.order.order_line.filtered(lambda line: line.product_id == hanger)
        self.assertFalse(hanger_line.sale_line_id)

    def test_confirming_again_quotes_once(self):
        """A cancelled order warns its quotation; approved again, it is not quoted
        twice."""
        self._quantity(self.size_s, 12.0)
        self.order.button_confirm()
        sale_order = self._customer_quotations()

        self.order.button_cancel()
        self.assertTrue(sale_order.activity_ids)
        self.order.button_draft()
        self.order.button_confirm()
        self.assertEqual(self._customer_quotations(), sale_order)
        self.assertEqual(
            self.env["sale.order"].sudo().search_count([("origin", "=", self.order.name)]), 1,
        )

    def test_vendor_pack_is_quoted_in_units(self):
        pack = self.env["uom.uom"].sudo().create({
            "name": "Test Pack of 6",
            "relative_factor": 6.0,
            "relative_uom_id": self.shorts.uom_id.id,
        })
        self._quantity(self.size_s, 2.0)
        self.order.order_line.uom_id = pack
        self.order.button_confirm()

        self.assertRecordValues(self.order.order_line.sudo().sale_line_id, [{
            "product_uom_id": self.shorts.uom_id.id,
            "product_uom_qty": 12.0,
        }])
