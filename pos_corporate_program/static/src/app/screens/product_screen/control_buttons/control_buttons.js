import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { CorporateMemberPopup } from "@pos_corporate_program/app/components/popups/corporate_member_popup/corporate_member_popup";

patch(ControlButtons.prototype, {
    get hasCorporatePrograms() {
        return this.pos.models["pos.corporate.program.member"].length > 0;
    },
    async clickCorporateProgram() {
        const order = this.currentOrder;
        const member = await makeAwaitable(this.dialog, CorporateMemberPopup, {
            members: this.pos.models["pos.corporate.program.member"].getAll(),
            currentMemberId: order.corporate_member_id?.id,
        });
        if (member === undefined) {
            return;
        }
        if (member === false) {
            this.pos.removeCorporateProgram(order);
            return;
        }
        const remaining = await this.pos.applyCorporateMember(order, member);
        if (remaining !== false) {
            this.notification.add(
                _t("%(employee)s has %(amount)s left this period.", {
                    employee: member.name,
                    amount: this.pos.formatCurrency(remaining),
                }),
                { type: remaining > 0 ? "success" : "warning" }
            );
        }
    },
});
