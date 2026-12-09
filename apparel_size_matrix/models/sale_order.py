from odoo import models


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = ["sale.order", "size.matrix.mixin"]

    def _get_size_matrix_depends(self):
        return [
            *super()._get_size_matrix_depends(),
            "order_line.product_id",
            "order_line.product_uom_qty",
            "order_line.price_unit",
            "order_line.price_subtotal",
            "order_line.price_total",
            "order_line.tax_ids",
            "order_line.sequence",
            "order_line.display_type",
            "order_line.name",
            "order_line.product_no_variant_attribute_value_ids",
            "document_tax_mode",
            "partner_id",
            "currency_id",
        ]

    def _get_size_matrix_lines_field(self):
        return "order_line"

    def _get_size_matrix_quantity_field(self):
        return "product_uom_qty"

    def _get_size_matrix_product_lines(self):
        return self.order_line.filtered(
            lambda line: not line.display_type and not line.combo_item_id,
        )

    def _get_size_matrix_partner(self):
        return self.partner_id

    def _can_remove_size_matrix_lines(self):
        return self.state in ("draft", "sent")

    def _update_size_matrix_line_descriptions(self, lines):
        # The description lists the compositions, but is only computed from the product.
        lang = self._get_lang()
        for line in lines:
            line_in_lang = line.with_context(lang=lang)
            line.name = line_in_lang._get_sale_order_line_multiline_description_sale()

    # -------------------------------------------------------------------------
    # Quotation report
    # -------------------------------------------------------------------------

    def _get_size_matrix_report_lines(self):
        self.ensure_one()
        return self._get_order_lines_to_report() & self._get_size_matrix_lines()

    def _get_size_matrix_report_amount_field(self):
        # The quotation prints its amounts as the company setting says.
        return "price_total" if self.company_price_include == "tax_included" else "price_subtotal"
