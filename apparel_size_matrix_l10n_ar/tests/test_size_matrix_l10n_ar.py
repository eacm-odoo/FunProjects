from odoo import Command
from odoo.tests import tagged

from odoo.addons.l10n_ar.tests.common import TestArCommon


@tagged("post_install_l10n", "post_install", "-at_install")
class TestSizeMatrixL10nAr(TestArCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal = cls._create_journal("preprinted")

        def ref(name):
            return cls.env.ref(f"apparel_size_matrix.{name}")

        cls.size_s = ref("product_attribute_value_size_s")
        cls.size_m = ref("product_attribute_value_size_m")
        cls.black = ref("product_attribute_value_color_black")
        cls.polyester = ref("product_attribute_value_composition_polyester")
        cls.shorts = cls.env["product.template"].create({
            "name": "Test Shorts",
            "size_scale_id": ref("product_size_scale_letter").id,
            "list_price": 100.0,
            "taxes_id": [Command.set(cls.tax_21.ids)],
        })

    def _invoice(self, partner):
        invoice = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": partner.id,
            "journal_id": self.journal.id,
        })
        invoice._apply_size_matrix_changes([
            {
                "op": "set_quantity",
                "product_template_id": self.shorts.id,
                "color_id": self.black.id,
                "composition_ids": self.polyester.ids,
                "size_id": size.id,
                "quantity": quantity,
            }
            for size, quantity in ((self.size_s, 2.0), (self.size_m, 3.0))
        ])
        return invoice

    def _render(self, invoice):
        return self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", invoice.ids,
        )[0].decode()

    def test_invoice_a_prints_the_vat_rates(self):
        """An A invoice prints the matrix without VAT, its rates under "% VAT"."""
        invoice = self._invoice(self.res_partner_adhoc)
        self.assertEqual(invoice.l10n_latam_document_type_id, self.document_type["invoice_a"])

        report = invoice._get_size_matrix_report()
        row = report["styles"][0]["rows"][0]
        self.assertAlmostEqual(row["price_unit"], 100.0)
        self.assertAlmostEqual(row["amount"], 500.0)
        self.assertEqual(row["taxes"], self.tax_21.tax_label)

        html = self._render(invoice)
        self.assertIn('name="size_matrix_table"', html)
        self.assertIn("<span>% VAT</span>", html)
        self.assertNotIn('name="invoice_line_table"', html)

    def test_invoice_b_prints_prices_with_vat(self):
        """A B invoice prints the matrix VAT included, without a taxes column."""
        invoice = self._invoice(self.partner_cf)
        self.assertEqual(invoice.l10n_latam_document_type_id, self.document_type["invoice_b"])

        report = invoice._get_size_matrix_report()
        row = report["styles"][0]["rows"][0]
        self.assertAlmostEqual(row["price_unit"], 121.0)
        self.assertAlmostEqual(row["amount"], 605.0)
        self.assertFalse(report["show_taxes"])
        # The matrix of the form keeps the prices of the lines.
        self.assertAlmostEqual(invoice.size_matrix["styles"][0]["rows"][0]["price_unit"], 100.0)

        html = self._render(invoice)
        self.assertIn('name="size_matrix_table"', html)
        self.assertNotIn('name="th_taxes"', html)
