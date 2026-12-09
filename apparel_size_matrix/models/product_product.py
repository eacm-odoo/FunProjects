from odoo import api, models


class ProductProduct(models.Model):
    _inherit = "product.product"

    @api.model_create_multi
    def create(self, vals_list):
        """Give the HS code of the style to its new variants (a new size or color)."""
        for vals in vals_list:
            if "hs_code" not in vals and vals.get("product_tmpl_id"):
                template = self.env["product.template"].browse(vals["product_tmpl_id"])
                if template.hs_code:
                    vals["hs_code"] = template.hs_code
        return super().create(vals_list)
