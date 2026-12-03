from odoo import api, models
from odoo.fields import Domain


class ProductPricelist(models.Model):
    _inherit = 'product.pricelist'

    @api.model
    def _load_pos_data_domain(self, data):
        # Program pricelists are applied by the program, not picked by the
        # cashier, so they are usually not among the shop's available ones.
        domain = super()._load_pos_data_domain(data)
        pricelists = self.env['pos.corporate.program']._get_pos_programs(data['pos.config']).pricelist_id
        if not pricelists:
            return domain
        base_pricelists = self.env['product.pricelist.item'].search([
            ('pricelist_id', 'in', pricelists.ids),
            ('base', '=', 'pricelist'),
            ('base_pricelist_id', '!=', False),
        ]).base_pricelist_id
        return list(Domain.OR([domain, [('id', 'in', (pricelists | base_pricelists).ids)]]))
