from odoo import models


class AccountMove(models.Model):
    _inherit = "account.move"

    def _get_size_matrix_report_line_prices(self, line):
        if self._get_name_invoice_report() != "l10n_ar.report_invoice_document":
            return super()._get_size_matrix_report_line_prices(line)
        # As the Argentinian report prints the other lines: with the VAT on the
        # documents that do not detail it, and else with the VAT rates only.
        prices = line._l10n_ar_prices_and_taxes()
        if self._l10n_ar_include_vat():
            taxes = []
        else:
            taxes = [
                tax.tax_label
                for tax in line.tax_ids
                if tax.tax_label and tax.tax_group_id.l10n_ar_vat_afip_code
            ]
        return {
            "price_unit": prices["price_unit"],
            "amount": prices["price_subtotal"],
            "taxes": taxes,
        }
