from datetime import datetime, time

from odoo import api, fields, models


class PosCorporateProgramMember(models.Model):
    _name = 'pos.corporate.program.member'
    _description = "POS Corporate Program Employee"
    _inherit = ['pos.load.mixin']
    _order = 'program_id, name, id'

    program_id = fields.Many2one(
        'pos.corporate.program',
        string="Program",
        required=True,
        index=True,
        ondelete='cascade',
    )
    partner_id = fields.Many2one(
        'res.partner',
        string="Employee",
        required=True,
        index=True,
    )
    name = fields.Char(related='partner_id.name', store=True)
    code = fields.Char(string="Employee Code", help="Badge or employee number the cashier can search for.")
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(related='program_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='program_id.currency_id')
    spent_amount = fields.Monetary(compute='_compute_balance', string="Spent This Period")
    remaining_amount = fields.Monetary(compute='_compute_balance', string="Left This Period")

    _program_partner_unique = models.Constraint(
        'UNIQUE (program_id, partner_id)',
        "An employee can only be listed once in a program.",
    )
    _program_code_unique = models.Constraint(
        'UNIQUE (program_id, code)',
        "This employee code is already used in the program.",
    )

    @api.depends('name', 'code')
    def _compute_display_name(self):
        for member in self:
            member.display_name = f"{member.name} ({member.code})" if member.code else member.name

    def _compute_balance(self):
        # _origin: rows being edited in the program form are new records.
        spent_by_member = self._origin._get_spent_amounts()
        for member in self:
            member.spent_amount = spent_by_member.get(member._origin, 0.0)
            member.remaining_amount = member.program_id.allowance_amount - member.spent_amount

    def _get_spent_amounts(self, day=None, exclude_orders=None):
        """Return ``{member: amount}``, the amount each program covered for its
        employees in the period that contains ``day`` (today by default).

        Refunds paid back through the program carry a negative amount, so they
        give the allowance back. Period bounds are compared with the order date
        stored in UTC.
        """
        result = {}
        for program, members in self.grouped('program_id').items():
            date_from, date_to = program._get_period_bounds(day)
            domain = [
                ('corporate_member_id', 'in', members.ids),
                ('state', 'in', ('paid', 'done')),
                ('date_order', '>=', datetime.combine(date_from, time.min)),
                ('date_order', '<=', datetime.combine(date_to, time.max)),
            ]
            if exclude_orders:
                domain.append(('id', 'not in', exclude_orders.ids))
            result.update(self.env['pos.order']._read_group(
                domain,
                ['corporate_member_id'],
                ['corporate_amount:sum'],
            ))
        return result

    def get_pos_balance(self):
        """Return the allowance left in the current period, for the till."""
        self.ensure_one()
        return max(self.remaining_amount, 0.0)

    @api.model
    def _load_pos_data_domain(self, data):
        return [('program_id', 'in', data['pos.corporate.program'].ids)]

    @api.model
    def _load_pos_data_fields(self, config):
        return ['id', 'program_id', 'name', 'code']

    @api.model
    def _load_pos_data_dependencies(self):
        return ['pos.corporate.program']
