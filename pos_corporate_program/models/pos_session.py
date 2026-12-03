from odoo import api, models


class PosSession(models.Model):
    _inherit = 'pos.session'

    @api.model
    def _load_pos_data_models(self, config):
        # The members' domain reads the loaded programs, so programs come first.
        return super()._load_pos_data_models(config) + [
            'pos.corporate.program',
            'pos.corporate.program.member',
        ]
