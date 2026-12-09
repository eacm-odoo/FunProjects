import json

from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestSizeMatrixAccount(AccountTestInvoicingCommon):

    @classmethod
    def get_default_groups(cls):
        # The test user also makes the orders it invoices.
        return super().get_default_groups() | cls.quick_ref("sales_team.group_sale_manager")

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
        cls.shorts = cls.env["product.template"].create({
            "name": "Test Shorts",
            "description_sale": "Elastic waist",
            "size_scale_id": cls.letter_scale.id,
            "list_price": 10.0,
            "standard_price": 4.0,
            "invoice_policy": "order",
            "purchase_method": "purchase",
            "taxes_id": [Command.set(cls.tax_sale_a.ids)],
            "supplier_taxes_id": [Command.set(cls.tax_purchase_a.ids)],
        })

    def _quantity_changes(self, color, compositions, quantity_by_size):
        return [
            {
                "op": "set_quantity",
                "product_template_id": self.shorts.id,
                "color_id": color.id,
                "composition_ids": compositions.ids,
                "size_id": size.id,
                "quantity": quantity,
            }
            for size, quantity in quantity_by_size.items()
        ]

    def _style(self, document):
        styles = document._get_size_matrix()["styles"]
        self.assertEqual(len(styles), 1)
        return styles[0]

    def _new_invoice(self):
        return self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.partner_a.id,
        })

    def test_invoice_of_a_sales_order(self):
        """The invoice keeps the compositions, the sizes picked on the order and the
        codes of the customer."""
        self.shorts.set_customer_code(self.partner_a.id, "PA-100")
        order = self.env["sale.order"].create({"partner_id": self.partner_a.id})
        picked_sizes = self.size_s | self.size_m | self.size_l
        order._apply_size_matrix_changes([
            {
                "op": "set_sizes",
                "product_template_id": self.shorts.id,
                "scale_id": self.letter_scale.id,
                "size_ids": picked_sizes.ids,
            },
            *self._quantity_changes(
                self.black, self.polyester, {self.size_s: 2.0, self.size_m: 3.0},
            ),
            *self._quantity_changes(self.navy, self.polyester | self.elastane, {self.size_m: 1.0}),
        ])
        order.action_confirm()
        invoice = order._create_invoices()

        self.assertEqual(
            invoice.invoice_line_ids.product_no_variant_attribute_value_ids,
            order.order_line.product_no_variant_attribute_value_ids,
        )
        style = self._style(invoice)
        self.assertEqual([size["id"] for size in style["sizes"]], picked_sizes.ids)
        self.assertEqual([row["quantity"] for row in style["rows"]], [5.0, 1.0])
        self.assertEqual(style["customer_code"], "PA-100")
        self.assertEqual(invoice.size_matrix["partner_id"], self.partner_a.id)

    def test_bill_of_a_purchase_order(self):
        """A bill shows the codes of the customer its goods were bought for."""
        self.shorts.set_customer_code(self.partner_a.id, "PA-100")
        self.shorts.set_customer_code(self.partner_b.id, "PB-200")
        order = self.env["purchase.order"].create({
            "partner_id": self.partner_a.id,
            "customer_id": self.partner_b.id,
        })
        order._apply_size_matrix_changes(
            self._quantity_changes(
                self.black, self.elastane, {self.size_s: 4.0, self.size_xl: 2.0},
            ),
        )
        order.button_confirm()
        order.action_create_invoice()
        bill = order.invoice_ids

        bill_lines = bill.invoice_line_ids
        self.assertEqual(
            bill_lines.product_no_variant_attribute_value_ids.product_attribute_value_id,
            self.elastane,
        )
        self.assertTrue(all("Composition: Elastane" in line.name for line in bill_lines))
        style = self._style(bill)
        self.assertEqual(style["customer_code"], "PB-200")
        self.assertEqual(style["quantity"], 6.0)

    def test_invoice_typed_in_the_matrix(self):
        invoice = self._new_invoice()
        invoice._apply_size_matrix_changes([
            *self._quantity_changes(self.black, self.polyester, {self.size_s: 2.0}),
            {
                "op": "set_price",
                "product_template_id": self.shorts.id,
                "color_id": self.black.id,
                "composition_ids": self.polyester.ids,
                "price_unit": 8.5,
            },
            *self._quantity_changes(self.black, self.polyester, {self.size_m: 3.0}),
        ])

        lines = invoice.invoice_line_ids
        self.assertEqual(lines.product_id.product_tmpl_id, self.shorts)
        self.assertEqual(lines.mapped("price_unit"), [8.5, 8.5])
        self.assertEqual(lines.tax_ids, self.tax_sale_a)
        self.assertEqual(set(lines.mapped("name")), {"Elastic waist\nComposition: Polyester"})
        self.assertAlmostEqual(invoice.amount_untaxed, 5 * 8.5)

        invoice._apply_size_matrix_changes(
            self._quantity_changes(self.black, self.polyester, {self.size_s: 0.0}),
        )
        self.assertEqual(len(invoice.invoice_line_ids), 1)

    def test_onchange(self):
        """In the form, a cell typed in a new invoice adds a line priced and taxed from
        the product, and leaves the saved invoice untouched."""
        invoice = self._new_invoice()
        new_invoice = invoice.new(origin=invoice)
        new_invoice.size_matrix_update = json.dumps(
            self._quantity_changes(self.black, self.polyester, {self.size_s: 2.0}),
        )
        new_invoice._onchange_size_matrix_update()

        line = new_invoice.invoice_line_ids
        self.assertEqual(line.product_id.product_tmpl_id, self.shorts)
        self.assertEqual(line.price_unit, 10.0)
        # The taxes of a new line are new records too: compare their origin.
        self.assertEqual(line.tax_ids._origin, self.tax_sale_a)
        self.assertFalse(invoice.invoice_line_ids)

    def test_journal_entry_has_no_matrix(self):
        entry = self.env["account.move"].create({
            "move_type": "entry",
            "line_ids": [
                Command.create({
                    "account_id": self.company_data["default_account_revenue"].id,
                    "credit": 10.0,
                }),
                Command.create({
                    "account_id": self.company_data["default_account_expense"].id,
                    "debit": 10.0,
                }),
            ],
        })

        self.assertEqual(entry.size_matrix["other_lines"], [])

    def test_invoice_report(self):
        """The invoice prints the styles as a matrix, compact, and leaves the standard
        table out while it has nothing else to print."""
        invoice = self._new_invoice()
        invoice._apply_size_matrix_changes(
            self._quantity_changes(
                self.black, self.polyester, {self.size_s: 2.0, self.size_m: 3.0},
            ),
        )

        report = invoice._get_size_matrix_report()
        self.assertEqual(report["styles"][0]["description"], "Elastic waist")
        self.assertEqual(report["quantity"], 5.0)
        self.assertTrue(report["show_taxes"])

        def render():
            return self.env["ir.actions.report"]._render_qweb_html(
                "account.account_invoices", invoice.ids,
            )[0].decode()

        html = render()
        self.assertIn('name="size_matrix_table"', html)
        self.assertIn("o_apparel_compact_document", html)
        self.assertNotIn('name="invoice_line_table"', html)

        invoice.invoice_line_ids = [
            Command.create({"product_id": self.product_a.id, "quantity": 1.0}),
        ]
        self.assertIn('name="invoice_line_table"', render())
