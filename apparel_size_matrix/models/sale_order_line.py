from odoo import models
from odoo.fields import Command


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _prepare_invoice_line(self, **optional_values):
        values = super()._prepare_invoice_line(**optional_values)
        if values.get("display_type") == "product" and self.product_no_variant_attribute_value_ids:
            values["product_no_variant_attribute_value_ids"] = [
                Command.set(self.product_no_variant_attribute_value_ids.ids),
            ]
        return values
