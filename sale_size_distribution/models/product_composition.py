from odoo import fields, models


class ProductComposition(models.Model):
    _name = "product.composition"
    _description = "Product Composition"
    _order = "name"

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    product_tmpl_ids = fields.One2many(
        comodel_name="product.template",
        inverse_name="composition_id",
        string="Products",
    )
    product_count = fields.Integer(compute="_compute_product_count")

    _name_uniq = models.Constraint(
        "unique (name)",
        "This composition already exists.",
    )

    def _compute_product_count(self):
        counts = dict(
            self.env["product.template"]._read_group(
                domain=[("composition_id", "in", self.ids)],
                groupby=["composition_id"],
                aggregates=["__count"],
            )
        )
        for composition in self:
            composition.product_count = counts.get(composition, 0)
