from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    composition_id = fields.Many2one(related="product_id.composition_id")
