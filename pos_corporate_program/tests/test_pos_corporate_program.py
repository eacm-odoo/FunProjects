from datetime import datetime, time, timedelta

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import date_utils

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged('post_install', '-at_install')
class TestPosCorporateProgram(TestPoSCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.config = cls.basic_config
        cls.corporate_customer = cls.env['res.partner'].create({
            'name': 'Atlas Logistics',
            'is_company': True,
        })
        cls.employee = cls.env['res.partner'].create({
            'name': 'Ana Torres',
            'parent_id': cls.corporate_customer.id,
        })
        cls.boot = cls.create_product('Safety Boot', cls.categ_basic, 150.0)
        cls.sneaker = cls.create_product('Canvas Sneaker', cls.categ_basic, 80.0)
        cls.program_pricelist = cls.env['product.pricelist'].create({
            'name': 'Atlas Logistics program',
            'currency_id': cls.company_currency.id,
        })
        cls.program = cls.env['pos.corporate.program'].create({
            'name': 'Atlas safety footwear',
            'partner_id': cls.corporate_customer.id,
            'allowance_amount': 500.0,
            'period': 'quarter',
            'payment_method_id': cls.pay_later_pm.id,
            'pricelist_id': cls.program_pricelist.id,
            'product_tmpl_ids': [Command.set(cls.boot.product_tmpl_id.ids)],
        })
        cls.member = cls.env['pos.corporate.program.member'].create({
            'program_id': cls.program.id,
            'partner_id': cls.employee.id,
            'code': 'AT-1001',
        })

    def setUp(self):
        super().setUp()
        self.open_new_session()

    def _create_order(self, quantity, program_amount, member=True, date_order=None):
        """Sell ``quantity`` boots to the corporate customer; the program pays
        ``program_amount`` and the employee pays the rest by bank."""
        total = self.boot.lst_price * quantity
        payments = [(self.pay_later_pm, program_amount)]
        if total != program_amount:
            payments.append((self.bank_pm1, total - program_amount))
        ui_args = {}
        if member:
            ui_args['corporate_member_id'] = self.member.id
        if date_order:
            ui_args['date_order'] = fields.Datetime.to_string(date_order)
        orders = self._create_orders([{
            'pos_order_lines_ui_args': [(self.boot, quantity)],
            'customer': self.corporate_customer,
            'payments': payments,
            'pos_order_ui_args': ui_args,
        }])
        return next(iter(orders.values()))

    def _assert_balance(self, spent, remaining):
        self.member.invalidate_recordset(['spent_amount', 'remaining_amount'])
        self.assertEqual(self.member.spent_amount, spent)
        self.assertEqual(self.member.remaining_amount, remaining)

    def test_order_spends_allowance(self):
        order = self._create_order(1, 120.0)

        self.assertEqual(order.state, 'paid')
        self.assertEqual(order.corporate_program_id, self.program)
        self.assertEqual(order.corporate_employee_id, self.employee)
        self.assertEqual(order.corporate_amount, 120.0)
        self.assertFalse(order.corporate_over_allowance)
        self._assert_balance(120.0, 380.0)
        self.assertEqual(self.member.get_pos_balance(), 380.0)

    def test_order_without_program_is_not_counted(self):
        self._create_order(1, 150.0, member=False)

        self._assert_balance(0.0, 500.0)

    def test_refund_gives_allowance_back(self):
        self._create_order(1, 150.0)
        self._create_order(-1, -150.0)

        self._assert_balance(0.0, 500.0)

    def test_previous_period_is_not_counted(self):
        start = date_utils.start_of(fields.Date.context_today(self.member), 'quarter')
        last_quarter = datetime.combine(start - timedelta(days=1), time(12, 0))
        order = self._create_order(1, 150.0, date_order=last_quarter)

        self.assertEqual(order.date_order, last_quarter)
        self._assert_balance(0.0, 500.0)

    def test_order_over_allowance_is_flagged(self):
        first = self._create_order(3, 450.0)
        second = self._create_order(1, 150.0)

        self.assertFalse(first.corporate_over_allowance)
        self.assertTrue(second.corporate_over_allowance)
        self._assert_balance(600.0, -100.0)
        self.assertEqual(self.member.get_pos_balance(), 0.0)

    def test_covered_amount_is_owed_by_corporate_customer(self):
        self._create_order(1, 120.0)
        self.pos_session.close_session_from_ui()

        receivable = self.corporate_customer.property_account_receivable_id
        lines = self.env['account.move.line'].search([
            ('partner_id', '=', self.corporate_customer.id),
            ('account_id', '=', receivable.id),
            ('parent_state', '=', 'posted'),
        ])
        self.assertEqual(sum(lines.mapped('balance')), 120.0)
        self.assertFalse(self.env['account.move.line'].search_count([
            ('partner_id', '=', self.employee.id),
            ('account_id', '=', receivable.id),
        ]))

    def test_receipt_shows_program(self):
        order = self._create_order(1, 120.0)

        program_data = order.order_receipt_generate_data()['extra_data']['corporate_program']
        self.assertEqual(program_data['program'], self.program.name)
        self.assertEqual(program_data['employee'], self.employee.name)
        self.assertEqual(program_data['covered'], order._order_receipt_format_currency(120.0))
        self.assertEqual(program_data['remaining'], order._order_receipt_format_currency(380.0))

    def test_pos_loads_programs_and_their_records(self):
        # Neither of these can be used in the shop: other shop, other payment method.
        other_shop_program = self.program.copy({
            'name': 'Other shop',
            'config_ids': [Command.set(self.other_currency_config.ids)],
        })
        foreign_method = self.env['pos.payment.method'].create({
            'name': 'Unused Customer Account',
            'type': 'pay_later',
        })
        other_method_program = self.program.copy({
            'name': 'Unused method',
            'payment_method_id': foreign_method.id,
        })

        data = self.pos_session.load_data({
            'models': [
                'pos.corporate.program', 'pos.corporate.program.member',
                'res.partner', 'product.pricelist',
            ],
            'only_records': True,
        })

        def loaded_ids(model):
            return {record['id'] for record in data[model]}

        self.assertIn(self.program.id, loaded_ids('pos.corporate.program'))
        self.assertNotIn(other_shop_program.id, loaded_ids('pos.corporate.program'))
        self.assertNotIn(other_method_program.id, loaded_ids('pos.corporate.program'))
        self.assertIn(self.member.id, loaded_ids('pos.corporate.program.member'))
        self.assertIn(self.corporate_customer.id, loaded_ids('res.partner'))
        self.assertIn(self.program_pricelist.id, loaded_ids('product.pricelist'))

    def test_payment_method_must_be_customer_account(self):
        with self.assertRaises(ValidationError):
            self.program.payment_method_id = self.bank_pm1
