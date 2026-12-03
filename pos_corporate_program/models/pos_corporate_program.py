from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import date_utils


class PosCorporateProgram(models.Model):
    _name = 'pos.corporate.program'
    _description = "POS Corporate Program"
    _inherit = ['pos.load.mixin']
    _order = 'name, id'
    _check_company_auto = True

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company',
        required=True,
        index=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one(
        'res.partner',
        string="Corporate Customer",
        required=True,
        index=True,
        check_company=True,
        help="Customer billed for the part of the purchases the program covers.",
    )
    allowance_amount = fields.Monetary(
        string="Allowance per Employee",
        required=True,
        help="Amount the corporate customer covers for each employee and period, taxes included.",
    )
    period = fields.Selection(
        selection=[
            ('month', "Month"),
            ('quarter', "Quarter"),
            ('year', "Year"),
        ],
        required=True,
        default='quarter',
        help="Calendar period after which the allowance starts again. Unused allowance is lost.",
    )
    product_tmpl_ids = fields.Many2many(
        'product.template',
        string="Allowed Products",
        check_company=True,
        domain=[('available_in_pos', '=', True)],
        help="Only these products can be sold under the program.",
    )
    pricelist_id = fields.Many2one(
        'product.pricelist',
        string="Pricelist",
        check_company=True,
        help="Negotiated prices applied to the order once the program is set on it.",
    )
    payment_method_id = fields.Many2one(
        'pos.payment.method',
        string="Payment Method",
        required=True,
        check_company=True,
        domain=[('type', '=', 'pay_later')],
        help="Customer Account payment method that records the covered amount as a debt "
             "of the corporate customer. It must be enabled in the shops.",
    )
    config_ids = fields.Many2many(
        'pos.config',
        string="Shops",
        check_company=True,
        help="Leave empty to offer the program in every shop of the company.",
    )
    date_start = fields.Date(string="Valid From")
    date_end = fields.Date(string="Valid Until")
    member_ids = fields.One2many(
        'pos.corporate.program.member',
        'program_id',
        string="Employees",
    )
    member_count = fields.Integer(compute='_compute_member_count', string="Employee Count")
    order_count = fields.Integer(compute='_compute_order_count', string="Order Count")

    _allowance_positive = models.Constraint(
        'CHECK (allowance_amount > 0)',
        "The allowance per employee must be positive.",
    )

    @api.depends('member_ids')
    def _compute_member_count(self):
        for program in self:
            program.member_count = len(program.member_ids)

    def _compute_order_count(self):
        counts = dict(self.env['pos.order']._read_group(
            [('corporate_program_id', 'in', self.ids)],
            ['corporate_program_id'],
            ['__count'],
        ))
        for program in self:
            program.order_count = counts.get(program, 0)

    @api.constrains('payment_method_id')
    def _check_payment_method_type(self):
        for program in self:
            if program.payment_method_id.type != 'pay_later':
                raise ValidationError(_(
                    "The payment method of program %(program)s must be a Customer Account method.",
                    program=program.name,
                ))

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for program in self:
            if program.date_start and program.date_end and program.date_start > program.date_end:
                raise ValidationError(_(
                    "Program %(program)s ends before it starts.",
                    program=program.name,
                ))

    def _get_period_bounds(self, day=None):
        """Return the first and the last day of the period that contains ``day``."""
        self.ensure_one()
        day = day or fields.Date.context_today(self)
        return date_utils.start_of(day, self.period), date_utils.end_of(day, self.period)

    @api.model
    def _get_pos_programs(self, config):
        """Return the programs a shop can use today."""
        today = fields.Date.context_today(self)
        return self.search([
            ('company_id', '=', config.company_id.id),
            ('payment_method_id', 'in', config.payment_method_ids.ids),
            '|', ('config_ids', '=', False), ('config_ids', 'in', config.ids),
            '|', ('date_start', '=', False), ('date_start', '<=', today),
            '|', ('date_end', '=', False), ('date_end', '>=', today),
        ])

    @api.model
    def _load_pos_data_domain(self, data):
        return [('id', 'in', self._get_pos_programs(data['pos.config']).ids)]

    @api.model
    def _load_pos_data_fields(self, config):
        return [
            'id', 'name', 'partner_id', 'allowance_amount', 'period',
            'product_tmpl_ids', 'pricelist_id', 'payment_method_id',
        ]

    def action_view_orders(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('point_of_sale.action_pos_pos_form')
        action['domain'] = [('corporate_program_id', '=', self.id)]
        action['context'] = {'search_default_corporate_employee': 1}
        return action
