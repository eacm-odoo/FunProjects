from odoo import models
from odoo.fields import Command


class AccountMove(models.Model):
    _name = "account.move"
    _inherit = ["account.move", "size.matrix.mixin"]

    def _get_size_matrix_depends(self):
        return [
            *super()._get_size_matrix_depends(),
            "invoice_line_ids.product_id",
            "invoice_line_ids.quantity",
            "invoice_line_ids.price_unit",
            "invoice_line_ids.price_subtotal",
            "invoice_line_ids.price_total",
            "invoice_line_ids.tax_ids",
            "invoice_line_ids.sequence",
            "invoice_line_ids.display_type",
            "invoice_line_ids.name",
            "invoice_line_ids.product_no_variant_attribute_value_ids",
            "invoice_line_ids.sale_line_ids",
            "invoice_line_ids.purchase_line_id",
            "document_tax_mode",
            "move_type",
            "partner_id",
            "currency_id",
        ]

    def _get_size_matrix_lines_field(self):
        return "invoice_line_ids"

    def _get_size_matrix_quantity_field(self):
        return "quantity"

    def _get_size_matrix_product_lines(self):
        if not self.is_invoice(include_receipts=True):
            # Journal entries have no matrix.
            return self.env["account.move.line"]
        return self.invoice_line_ids.filtered(lambda line: line.display_type == "product")

    def _get_size_matrix_partner(self):
        if self.is_purchase_document(include_receipts=True):
            # The codes of a bill are those of the customer its goods were bought for.
            purchase_orders = self.sudo().invoice_line_ids.purchase_line_id.order_id
            return purchase_orders.customer_id[:1].with_env(self.env)
        return self.partner_id

    def _can_remove_size_matrix_lines(self):
        return self.state == "draft"

    def _get_size_matrix_default_layout_style(self, template):
        # An invoice shows the sizes picked on the orders it comes from.
        lines = self.sudo().invoice_line_ids
        for order in (*lines.sale_line_ids.order_id, *lines.purchase_line_id.order_id):
            for style in order.size_matrix_layout or []:
                if style["product_template_id"] == template.id:
                    return dict(style, pending_rows=[])
        return super()._get_size_matrix_default_layout_style(template)

    def _prepare_size_matrix_line_values(self, product, quantity, composition_ptavs, sequence):
        # The other values of an invoice line are computed from its product.
        return {
            "display_type": "product",
            "product_id": product.id,
            "quantity": quantity,
            "product_no_variant_attribute_value_ids": [Command.set(composition_ptavs.ids)],
            "sequence": sequence,
        }

    def _setup_size_matrix_line(self, line, row_line):
        super()._setup_size_matrix_line(line, row_line)
        self._update_size_matrix_line_descriptions(line)

    def _update_size_matrix_line_descriptions(self, lines):
        # The description of an invoice line only comes from the product: list the
        # compositions under it, as sales and purchase lines do.
        lang = self._get_lang()
        is_sale = self.is_sale_document(include_receipts=True)
        for line in lines:
            line_in_lang = line.with_context(lang=lang) if lang else line
            product = line_in_lang.product_id
            description = product.description_sale if is_sale else product.description_purchase
            no_variant_values = [
                f"{value.attribute_id.name}: {value.name}"
                for value in line_in_lang.product_no_variant_attribute_value_ids
            ]
            line.name = "\n".join(filter(None, [description, *no_variant_values])) or False

    # -------------------------------------------------------------------------
    # Invoice report
    # -------------------------------------------------------------------------

    def _get_size_matrix_report_lines(self):
        self.ensure_one()
        return self._get_move_lines_to_report() & self._get_size_matrix_lines()

    def _get_size_matrix_report_description(self, template):
        if self.is_sale_document(include_receipts=True):
            return template.description_sale
        return template.description_purchase
