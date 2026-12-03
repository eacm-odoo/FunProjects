import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";

patch(OrderPaymentValidation.prototype, {
    async isOrderValid(isForceValidate) {
        if (!(await super.isOrderValid(...arguments))) {
            return false;
        }
        return await this.checkCorporateAllowance();
    },
    /**
     * Ask the server for the allowance left right before validating, so two
     * tills cannot spend the same allowance.
     */
    async checkCorporateAllowance() {
        const order = this.order;
        const member = order.corporate_member_id;
        const currency = this.pos.currency;
        const amount = order.getCorporateAmount();
        if (!member || !currency.isPositive(amount)) {
            return true;
        }
        let remaining;
        try {
            remaining = await this.pos.fetchCorporateBalance(member);
        } catch {
            this.pos.dialog.add(AlertDialog, {
                title: _t("Connection needed"),
                body: _t("The employee's allowance can only be checked online."),
            });
            return false;
        }
        order.uiState.corporateRemaining = remaining;
        if (currency.isPositive(amount - remaining)) {
            this.pos.dialog.add(AlertDialog, {
                title: _t("Allowance exceeded"),
                body: _t(
                    "The program can cover at most %(remaining)s for %(employee)s. Lower the %(method)s payment and let the employee pay the rest.",
                    {
                        remaining: this.pos.formatCurrency(remaining),
                        employee: member.name,
                        method: order.corporateProgram.payment_method_id.name,
                    }
                ),
            });
            return false;
        }
        return true;
    },
});
