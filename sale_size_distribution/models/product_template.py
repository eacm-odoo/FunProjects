from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    style_code = fields.Char(
        help="Code of the style, shared by all the colors and sizes of the product.",
    )
    composition_id = fields.Many2one(
        comodel_name="product.composition",
        ondelete="restrict",
        help="Fabric composition of the product, printed on the quotation.",
    )
