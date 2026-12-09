from odoo import models
from odoo.fields import Command


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    def _prepare_account_move_line(self, move=False):
        values = super()._prepare_account_move_line(move=move)
        if values.get("display_type") == "product" and self.product_no_variant_attribute_value_ids:
            values["product_no_variant_attribute_value_ids"] = [
                Command.set(self.product_no_variant_attribute_value_ids.ids),
            ]
        return values

    def _prepare_stock_moves(self, picking=False):
        # The customer quotation links goods to sale lines, which sale_purchase_stock
        # reads here for every receipt move, while a buyer may have no right to read sales.
        if self.sale_line_id and not self.sale_line_id.has_access("read"):
            return super(PurchaseOrderLine, self.sudo())._prepare_stock_moves(picking=picking)
        return super()._prepare_stock_moves(picking=picking)

    def _prepare_customer_quotation_line_values(self):
        """Return the values of the sales line selling this line to the customer: the
        same variant, compositions and quantity, at the price of the customer."""
        self.ensure_one()
        uom, quantity = self.uom_id, self.product_qty
        if uom not in self.product_id._get_available_uoms():
            # A unit of the vendor only, such as its pack: sell the product units.
            uom, quantity = self.product_id.uom_id, self.product_uom_qty
        return {
            "product_id": self.product_id.id,
            "product_uom_id": uom.id,
            "product_uom_qty": quantity,
            "product_no_variant_attribute_value_ids": [
                Command.set(self.product_no_variant_attribute_value_ids.ids),
            ],
            "sequence": self.sequence,
            "purchase_line_ids": [Command.link(self.id)],
        }
