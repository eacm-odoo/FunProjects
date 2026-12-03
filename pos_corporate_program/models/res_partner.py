from odoo import api, models
from odoo.fields import Domain


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model
    def _load_pos_data_domain(self, data):
        # The till only loads a slice of the customers; make sure the corporate
        # customers are in it, since the program sets them on the order.
        domain = super()._load_pos_data_domain(data)
        partners = self.env['pos.corporate.program']._get_pos_programs(data['pos.config']).partner_id
        if not partners:
            return domain
        return list(Domain.OR([domain, [('id', 'in', partners.ids)]]))
