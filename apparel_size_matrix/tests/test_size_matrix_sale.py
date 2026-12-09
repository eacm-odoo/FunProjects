import base64
import json

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.sale.tests.common import SaleCommon

# A 1x1 white PNG.
PNG_IMAGE = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d49444154789c63f8ffff3f0005fe02fea7d6a4a40000"
        "000049454e44ae426082",
    ),
).decode()


@tagged("post_install", "-at_install")
class TestSizeMatrixSale(SaleCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def ref(name):
            return cls.env.ref(f"apparel_size_matrix.{name}")

        cls.size_s, cls.size_m, cls.size_l, cls.size_xl = (
            ref(f"product_attribute_value_size_{size}") for size in ("s", "m", "l", "xl")
        )
        cls.black = ref("product_attribute_value_color_black")
        cls.navy = ref("product_attribute_value_color_navy")
        cls.polyester = ref("product_attribute_value_composition_polyester")
        cls.elastane = ref("product_attribute_value_composition_elastane")
        cls.letter_scale = ref("product_size_scale_letter")
        # A base product: no attributes yet, the orders add them.
        cls.shorts = cls.env["product.template"].create({
            "name": "Test Shorts",
            "style_code": "TS-0001",
            "size_scale_id": cls.letter_scale.id,
            "hs_code": "6204.63",
            "list_price": 10.0,
            "taxes_id": [Command.clear()],
        })
        # The tests run as a salesman, who only sees their own orders.
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.partner.id,
            "user_id": cls._test_user.id,
            "order_line": [Command.create({"product_id": cls.product.id, "product_uom_qty": 1.0})],
        })

    def _quantity(self, size, color, quantity, compositions=None, order=None):
        compositions = self.polyester if compositions is None else compositions
        (order or self.order)._apply_size_matrix_changes([{
            "op": "set_quantity",
            "product_template_id": self.shorts.id,
            "color_id": color.id,
            "composition_ids": compositions.ids,
            "size_id": size.id,
            "quantity": quantity,
        }])

    def _row_change(self, op, color, compositions=None, **values):
        compositions = self.polyester if compositions is None else compositions
        return {
            "op": op,
            "product_template_id": self.shorts.id,
            "color_id": color.id,
            "composition_ids": compositions.ids,
            **values,
        }

    def _shorts_lines(self, order=None):
        return (order or self.order).order_line.filtered(
            lambda line: line.product_id.product_tmpl_id == self.shorts,
        )

    def _style(self, order=None):
        styles = (order or self.order)._get_size_matrix()["styles"]
        self.assertEqual(len(styles), 1)
        return styles[0]

    def test_quantity_creates_the_variant_and_the_line(self):
        """A quantity typed for a size and color the product does not have yet links
        them to the product, creates the variant and the line, composition included."""
        self._quantity(self.size_s, self.black, 2.0)

        self.assertEqual(self.shorts._get_size_matrix_values("size"), self.size_s)
        self.assertEqual(self.shorts._get_size_matrix_values("color"), self.black)
        line = self._shorts_lines()
        self.assertEqual(line.product_uom_qty, 2.0)
        self.assertEqual(
            line.product_id.product_template_attribute_value_ids.product_attribute_value_id,
            self.size_s | self.black,
        )
        self.assertEqual(
            line.product_no_variant_attribute_value_ids.product_attribute_value_id,
            self.polyester,
        )
        self.assertIn("Polyester", line.name)

    def test_an_existing_variant_is_reused(self):
        """The same size and color with another composition is another line of the
        same variant: stock is kept per size and color."""
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_s, self.black, 3.0, compositions=self.elastane)

        lines = self._shorts_lines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(lines.product_id), 1)
        self.assertEqual(len(self.shorts.product_variant_ids), 1)

    def test_quantity_updates_and_removes_the_line(self):
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_s, self.black, 6.0)
        self.assertEqual(self._shorts_lines().product_uom_qty, 6.0)

        self._quantity(self.size_s, self.black, 0.0)
        self.assertFalse(self._shorts_lines())

    def test_quantity_zero_keeps_the_line_of_a_confirmed_order(self):
        self._quantity(self.size_s, self.black, 2.0)
        self.order.action_confirm()

        self._quantity(self.size_s, self.black, 0.0)
        self.assertEqual(self._shorts_lines().product_uom_qty, 0.0)

    def test_matrix(self):
        """The matrix groups the lines by style, then by color and composition, with
        the sizes of the scale as columns; the other products stay apart."""
        self.order._apply_size_matrix_changes([
            {"op": "add_style", "product_template_id": self.shorts.id},
        ])
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_m, self.black, 3.0)
        self._quantity(self.size_l, self.navy, 5.0, compositions=self.polyester | self.elastane)

        matrix = self.order._get_size_matrix()
        style = self._style()
        self.assertEqual(style["style_code"], "TS-0001")
        self.assertEqual(style["hs_code"], "6204.63")
        self.assertEqual(style["scale"]["id"], self.letter_scale.id)
        self.assertEqual(
            [size["name"] for size in style["sizes"]],
            ["XS", "S", "M", "L", "XL", "XXL"],
        )
        self.assertEqual([row["color"]["name"] for row in style["rows"]], ["Black", "Navy"])
        self.assertEqual(
            [composition["name"] for composition in style["rows"][1]["compositions"]],
            ["Polyester", "Elastane"],
        )
        self.assertEqual(
            [cell["quantity"] for cell in style["rows"][0]["cells"]],
            [0.0, 2.0, 3.0, 0.0, 0.0, 0.0],
        )
        self.assertEqual(style["rows"][0]["quantity"], 5.0)
        self.assertEqual(style["rows"][0]["price_unit"], 10.0)
        self.assertEqual(style["rows"][0]["amount"], 50.0)
        self.assertEqual(style["quantity"], 10.0)
        self.assertEqual(len(matrix["other_lines"]), 1)
        # The other products are not garments: out of the total units.
        self.assertEqual(matrix["quantity"], 10.0)

    def test_sizes_and_rows_without_quantities(self):
        """The columns picked for a style and the colors added without quantities are
        kept in the layout of the order."""
        self.order._apply_size_matrix_changes([
            {"op": "add_style", "product_template_id": self.shorts.id},
            {
                "op": "set_sizes",
                "product_template_id": self.shorts.id,
                "scale_id": self.letter_scale.id,
                "size_ids": (self.size_s | self.size_m | self.size_l).ids,
            },
            self._row_change("add_row", self.navy),
        ])

        style = self._style()
        self.assertEqual([size["name"] for size in style["sizes"]], ["S", "M", "L"])
        self.assertEqual(len(style["rows"]), 1)
        self.assertFalse(style["rows"][0]["has_lines"])
        self.assertFalse(self._shorts_lines())

        self._quantity(self.size_xl, self.navy, 4.0)
        style = self._style()
        # A size with a quantity is shown even if it was not picked.
        self.assertEqual([size["name"] for size in style["sizes"]], ["S", "M", "L", "XL"])
        self.assertTrue(style["rows"][0]["has_lines"])
        self.assertFalse(self.order.size_matrix_layout[0]["pending_rows"])

    def test_row_price(self):
        """A row has one price: setting it changes all its sizes, and a new size takes it."""
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_m, self.black, 3.0)
        self.order._apply_size_matrix_changes([
            self._row_change("set_price", self.black, price_unit=7.8),
        ])
        self._quantity(self.size_l, self.black, 1.0)
        # Kept as typed by hand: a new quantity does not bring back the list price.
        self._quantity(self.size_l, self.black, 2.0)

        self.assertEqual(set(self._shorts_lines().mapped("price_unit")), {7.8})
        self.assertAlmostEqual(self._style()["rows"][0]["amount"], 7 * 7.8)

    def test_row_compositions(self):
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_s, self.navy, 2.0, compositions=self.elastane)
        self.order._apply_size_matrix_changes([
            self._row_change(
                "set_compositions", self.black, new_composition_ids=self.elastane.ids,
            ),
        ])

        black_line = self._shorts_lines().filtered(
            lambda line: "Black" in line.product_id.display_name,
        )
        self.assertEqual(
            black_line.product_no_variant_attribute_value_ids.product_attribute_value_id,
            self.elastane,
        )
        self.assertIn("Elastane", black_line.name)
        self.assertNotIn("Polyester", black_line.name)

        self._quantity(self.size_m, self.black, 1.0)
        with self.assertRaises(UserError):
            # Black/Polyester exists again: Black/Elastane cannot become it.
            self.order._apply_size_matrix_changes([
                self._row_change(
                    "set_compositions",
                    self.black,
                    compositions=self.elastane,
                    new_composition_ids=self.polyester.ids,
                ),
            ])

    def test_remove_row_and_style(self):
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_s, self.navy, 2.0)
        self.order._apply_size_matrix_changes([self._row_change("remove_row", self.navy)])
        self.assertEqual(len(self._shorts_lines()), 1)

        self.order._apply_size_matrix_changes([
            {"op": "remove_style", "product_template_id": self.shorts.id},
        ])
        self.assertFalse(self._shorts_lines())
        self.assertFalse(self.order._get_size_matrix()["styles"])
        self.assertEqual(self.order.order_line.product_id, self.product)

    def test_onchange(self):
        """The changes typed in the form apply to the unsaved order only."""
        order = self.order.new(origin=self.order)
        order.size_matrix_update = json.dumps([{
            "op": "set_quantity",
            "product_template_id": self.shorts.id,
            "color_id": self.black.id,
            "composition_ids": [],
            "size_id": self.size_s.id,
            "quantity": 4.0,
        }])
        order._onchange_size_matrix_update()

        self.assertFalse(order.size_matrix_update)
        self.assertEqual(self._shorts_lines(order).product_uom_qty, 4.0)
        self.assertEqual(order.size_matrix["styles"][0]["quantity"], 4.0)
        self.assertFalse(self._shorts_lines())

    def test_style_with_other_attributes_is_refused(self):
        # Set up by a product manager: a salesman cannot edit attributes.
        material = self.env["product.attribute"].sudo().create({
            "name": "Material",
            "value_ids": [Command.create({"name": "Wool"}), Command.create({"name": "Silk"})],
        })
        self.shorts.sudo().attribute_line_ids = [
            Command.create({
                "attribute_id": material.id,
                "value_ids": [Command.set(material.value_ids.ids)],
            }),
        ]
        with self.assertRaises(UserError):
            self.order._apply_size_matrix_changes([
                {"op": "add_style", "product_template_id": self.shorts.id},
            ])

    def test_hs_code_of_the_style(self):
        """The HS code typed on a style without variants goes to its variants, and
        changing it on the style changes them all."""
        self._quantity(self.size_s, self.black, 1.0)
        self._quantity(self.size_m, self.navy, 1.0)
        self.assertEqual(set(self.shorts.product_variant_ids.mapped("hs_code")), {"6204.63"})

        self.shorts.with_user(self.sale_user).size_matrix_write_style({"hs_code": " 6204.69 "})
        self.assertEqual(self.shorts.hs_code, "6204.69")
        self.assertEqual(set(self.shorts.product_variant_ids.mapped("hs_code")), {"6204.69"})

    def test_style_fields_written_by_a_salesman(self):
        shorts = self.shorts.with_user(self.sale_user)
        shorts.size_matrix_write_style({"image_1920": PNG_IMAGE})
        self.assertTrue(self.shorts.image_128)
        self.assertTrue(self._style_of_new_order()["has_image"])
        with self.assertRaises(AccessError):
            shorts.size_matrix_write_style({"list_price": 1.0})

    def _style_of_new_order(self):
        order = self.env["sale.order"].create({"partner_id": self.partner.id})
        order._apply_size_matrix_changes([
            {"op": "add_style", "product_template_id": self.shorts.id},
        ])
        return self._style(order)

    def test_create_color(self):
        ProductTemplate = self.env["product.template"].with_user(self.sale_user)
        olive = ProductTemplate.size_matrix_create_color(" Olive ")
        self.assertEqual(olive["display_name"], "Olive")
        self.assertEqual(ProductTemplate.size_matrix_create_color("olive")["id"], olive["id"])
        color = self.env["product.attribute.value"].browse(olive["id"])
        self.assertEqual(color.attribute_id.size_matrix_role, "color")

    def test_customer_code_is_shared_by_the_contacts(self):
        contact = self.env["res.partner"].sudo().create({
            "name": "Buyer",
            "parent_id": self.partner.id,
        })
        self.shorts.with_user(self.sale_user).set_customer_code(contact.id, " AC-100 ")

        self.assertEqual(self.shorts.customer_code_ids.partner_id, self.partner)
        self.assertEqual(self.shorts._get_customer_code(self.partner), "AC-100")
        self._quantity(self.size_s, self.black, 1.0)
        self.assertEqual(self._style()["customer_code"], "AC-100")

        self.shorts.set_customer_code(self.partner.id, "")
        self.assertFalse(self.shorts.customer_code_ids)

    def test_quotation_report(self):
        """The quotation prints the styles as a matrix, and the other products in the
        standard table."""
        self.order._apply_size_matrix_changes([
            {"op": "add_style", "product_template_id": self.shorts.id},
        ])
        self._quantity(self.size_s, self.black, 2.0)
        self._quantity(self.size_m, self.navy, 3.0)
        self.env["product.customer.code"].create({
            "partner_id": self.partner.id,
            "product_tmpl_id": self.shorts.id,
            "code": "AC-100",
        })

        self.assertEqual(self.order._get_size_matrix_report_lines(), self._shorts_lines())
        report = self.order._get_size_matrix_report()
        self.assertTrue(report["show_hs_codes"])
        self.assertFalse(report["show_images"])
        self.assertEqual(report["quantity"], 5.0)

        html = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", self.order.ids,
        )[0].decode()
        self.assertIn('name="size_matrix_table"', html)
        self.assertIn("TS-0001", html)
        self.assertIn("AC-100", html)
        self.assertIn("6204.63", html)
        self.assertIn("Letter scale XS-XXL", html)
        self.assertIn("Total units", html)
        self.assertIn("o_main_table", html)

    def test_quotation_report_without_other_products(self):
        self.order.order_line.unlink()
        self._quantity(self.size_s, self.black, 2.0)

        html = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", self.order.ids,
        )[0].decode()
        self.assertIn('name="size_matrix_table"', html)
        self.assertNotIn("o_main_table", html)
