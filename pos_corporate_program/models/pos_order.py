from odoo import _, api, fields, models
from odoo.tools.misc import formatLang


class PosOrder(models.Model):
    _inherit = 'pos.order'

    corporate_member_id = fields.Many2one(
        'pos.corporate.program.member',
        string="Program Employee",
        readonly=True,
        index='btree_not_null',
    )
    corporate_program_id = fields.Many2one(
        related='corporate_member_id.program_id',
        store=True,
        string="Corporate Program",
    )
    corporate_employee_id = fields.Many2one(
        related='corporate_member_id.partner_id',
        store=True,
        string="Employee",
    )
    corporate_amount = fields.Monetary(
        compute='_compute_corporate_amount',
        store=True,
        string="Covered by Program",
    )
    corporate_over_allowance = fields.Boolean(
        string="Over Allowance",
        readonly=True,
        copy=False,
        help="The program covered more than the allowance left when the order reached the server.",
    )

    @api.depends('corporate_member_id', 'payment_ids.amount', 'payment_ids.payment_method_id')
    def _compute_corporate_amount(self):
        for order in self:
            method = order.corporate_member_id.program_id.payment_method_id
            order.corporate_amount = sum(
                order.payment_ids.filtered(lambda payment: payment.payment_method_id == method).mapped('amount')
            ) if method else 0.0

    def _process_saved_order(self, draft):
        # The order is still a draft here, before it is marked as paid. The
        # till already checked the balance, so a gap means another till spent
        # the allowance in between: flag the order instead of refusing it,
        # because a paid order the server rejects stays stuck in the till.
        if not draft and self.state == 'draft' and self.corporate_member_id and self.corporate_amount > 0:
            self._check_corporate_allowance()
        return super()._process_saved_order(draft)

    def _check_corporate_allowance(self):
        self.ensure_one()
        member = self.corporate_member_id
        spent = member._get_spent_amounts(day=self.date_order.date(), exclude_orders=self).get(member, 0.0)
        remaining = member.program_id.allowance_amount - spent
        if self.currency_id.compare_amounts(self.corporate_amount, remaining) > 0:
            self.corporate_over_allowance = True
            self.message_post(body=_(
                "The corporate program covered %(covered)s but %(employee)s only had %(remaining)s left.",
                covered=formatLang(self.env, self.corporate_amount, currency_obj=self.currency_id),
                employee=member.name,
                remaining=formatLang(self.env, max(remaining, 0.0), currency_obj=self.currency_id),
            ))
