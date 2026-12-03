from odoo import models


class PosOrderReceipt(models.AbstractModel):
    _inherit = 'pos.order.receipt'

    def order_receipt_generate_data(self, basic_receipt=False):
        """Add the corporate program block to the receipt.

        The JS counterpart is ``GeneratePrinterData.generateReceiptData`` in
        ``static/src/app/utils/printer/generate_printer_data.js``; both must
        produce the same keys.
        """
        data = super().order_receipt_generate_data(basic_receipt)
        member = self.corporate_member_id
        if member:
            data['extra_data']['corporate_program'] = {
                'program': member.program_id.name,
                'employee': member.name,
                'covered': self._order_receipt_format_currency(self.corporate_amount),
                'remaining': self._order_receipt_format_currency(max(member.remaining_amount, 0.0)),
            }
        return data
