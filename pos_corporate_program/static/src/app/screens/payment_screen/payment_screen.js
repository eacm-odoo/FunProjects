import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";

patch(PaymentScreen.prototype, {
    onMounted() {
        super.onMounted(...arguments);
        this.addCorporatePaymentLine();
    },
    /**
     * Add the program's share of the order as a Customer Account line: the
     * allowance left, up to what is due. The employee pays the rest. On a
     * refund, give back at most what the program paid on the refunded order.
     */
    async addCorporatePaymentLine() {
        const order = this.currentOrder;
        const program = order.corporateProgram;
        const method = program?.payment_method_id;
        if (!method || order.getCorporatePaymentLines().length) {
            return;
        }
        const due = order.getDefaultAmountDueToPayIn(method);
        let amount;
        if (this.pos.currency.isNegative(due)) {
            const refundedOrder = order.lines.find((line) => line.refunded_orderline_id)
                ?.refunded_orderline_id.order_id;
            amount = Math.max(due, -(refundedOrder?.corporate_amount || 0));
        } else {
            let remaining;
            try {
                remaining = await this.pos.fetchCorporateBalance(order.corporate_member_id);
            } catch {
                this.notification.add(
                    _t("The allowance could not be checked. Add the program payment by hand."),
                    { type: "warning" }
                );
                return;
            }
            order.uiState.corporateRemaining = remaining;
            amount = Math.min(due, remaining);
        }
        if (this.pos.currency.isZero(amount)) {
            if (!this.pos.currency.isNegative(due)) {
                this.notification.add(_t("No allowance left for this period."), {
                    type: "warning",
                });
            }
            return;
        }
        const result = order.addPaymentline(method);
        if (result.status) {
            result.data.setAmount(this.pos.currency.round(amount));
            this.numberBuffer.reset();
        }
    },
});
