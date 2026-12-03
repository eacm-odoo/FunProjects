from odoo import Command
from odoo.tests import tagged

from odoo.addons.sale.tests.common import SaleCommon


@tagged("post_install", "-at_install")
class TestSaleSizeDistribution(SaleCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.composition = cls.env["product.composition"].create({"name": "100% Polyester"})
        cls.size_attribute = cls.env["product.attribute"].create({
            "name": "Size",
            "value_ids": [
                Command.create({"name": "S", "sequence": 1}),
                Command.create({"name": "M", "sequence": 2}),
                Command.create({"name": "L", "sequence": 3}),
            ],
        })
        cls.color_attribute = cls.env["product.attribute"].create({
            "name": "Color",
            "value_ids": [
                Command.create({"name": "Black", "sequence": 1}),
                Command.create({"name": "Navy", "sequence": 2}),
            ],
        })
        cls.shorts = cls.env["product.template"].create({
            "name": "Test Shorts",
            "style_code": "TS-0001",
            "composition_id": cls.composition.id,
            "list_price": 10.0,
            "taxes_id": [Command.clear()],
            "product_add_mode": "matrix",
            "attribute_line_ids": [
                Command.create({
                    "attribute_id": cls.size_attribute.id,
                    "sequence": 1,
                    "value_ids": [Command.set(cls.size_attribute.value_ids.ids)],
                }),
                Command.create({
                    "attribute_id": cls.color_attribute.id,
                    "sequence": 2,
                    "value_ids": [Command.set(cls.color_attribute.value_ids.ids)],
                }),
            ],
        })
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.partner.id,
            "order_line": [
                Command.create({
                    "product_id": cls._get_shorts_variant("S", "Black").id,
                    "product_uom_qty": 2.0,
                }),
                Command.create({
                    "product_id": cls._get_shorts_variant("M", "Black").id,
                    "product_uom_qty": 3.0,
                }),
                Command.create({
                    "product_id": cls._get_shorts_variant("L", "Navy").id,
                    "product_uom_qty": 5.0,
                }),
                Command.create({"product_id": cls.product.id, "product_uom_qty": 1.0}),
            ],
        })

    @classmethod
    def _get_shorts_variant(cls, size_name, color_name):
        return cls.shorts.product_variant_ids.filtered(
            lambda variant: (
                set(variant.product_template_attribute_value_ids.mapped("name"))
                == {size_name, color_name}
            )
        )

    def _get_order_line(self, size_name, color_name):
        variant = self._get_shorts_variant(size_name, color_name)
        return self.order.order_line.filtered(lambda line: line.product_id == variant)

    def _get_other_product_line(self):
        return self.order.order_line.filtered(lambda line: line.product_id == self.product)

    def test_size_distribution_table(self):
        tables = self.order._get_size_distribution_tables()

        self.assertEqual(len(tables), 1)
        table = tables[0]
        self.assertEqual(table["product_template"], self.shorts)
        self.assertEqual(table["size_label"], "Size")
        self.assertEqual(table["row_label"], "Color")
        self.assertEqual(table["sizes"], ["S", "M", "L"])
        self.assertEqual(
            [
                (row["name"], row["quantities"], row["quantity"], row["price_unit"], row["amount"])
                for row in table["rows"]
            ],
            [
                ("Black", [2.0, 3.0, 0.0], 5.0, 10.0, 50.0),
                ("Navy", [0.0, 0.0, 5.0], 5.0, 10.0, 50.0),
            ],
        )
        self.assertEqual(table["size_quantities"], [2.0, 3.0, 5.0])
        self.assertEqual(table["quantity"], 10.0)
        self.assertEqual(table["amount"], 100.0)

    def test_row_price_is_the_amount_per_unit(self):
        """The sizes of a color can have different prices: quantity x price must still
        give the amount of the row."""
        self._get_order_line("M", "Black").price_unit = 20.0

        black_row = self.order._get_size_distribution_tables()[0]["rows"][0]

        self.assertEqual(black_row["amount"], 80.0)
        self.assertAlmostEqual(black_row["price_unit"], 16.0)

    def test_lines_printed_in_tables_leave_the_main_table(self):
        size_lines = self.order._get_size_distribution_lines()

        self.assertEqual(len(size_lines), 3)
        self.assertEqual(size_lines.product_template_id, self.shorts)
        self.assertEqual(
            self.order._get_order_lines_to_report() - size_lines,
            self._get_other_product_line(),
        )

    def test_print_variant_grids_off(self):
        self.order.report_grids = False

        self.assertFalse(self.order._get_size_distribution_lines())
        self.assertFalse(self.order._get_size_distribution_tables())

    def test_configurator_products_are_not_in_tables(self):
        self.shorts.sudo().product_add_mode = "configurator"

        self.assertFalse(self.order._get_size_distribution_lines())

    def test_composition_on_order_line(self):
        self.assertEqual(self._get_order_line("S", "Black").composition_id, self.composition)
        self.assertFalse(self._get_other_product_line().composition_id)

    def test_quotation_report(self):
        html = self._render_quotation()

        self.assertEqual(html.count("o_size_distribution_table"), 1)
        self.assertIn("TS-0001", html)
        self.assertIn("100% Polyester", html)
        self.assertIn("o_main_table", html)
        self.assertIn(self.product.name, html)

    def test_quotation_report_without_other_products(self):
        self._get_other_product_line().unlink()

        html = self._render_quotation()

        self.assertIn("o_size_distribution_table", html)
        self.assertNotIn("o_main_table", html)

    def _render_quotation(self):
        return self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", self.order.ids
        )[0].decode()
