import { Component, onMounted, proxy, signal, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";

const MAX_RESULTS = 50;

/**
 * Pick the employee whose corporate program pays for the order. The payload
 * is the chosen member, or `false` to take the order out of the program.
 */
export class CorporateMemberPopup extends Component {
    static template = "pos_corporate_program.CorporateMemberPopup";
    static components = { Dialog };
    props = useProps({
        members: t.array(),
        currentMemberId: t.number().optional(),
        getPayload: t.function(),
        close: t.function(),
    });

    inputRef = signal.ref();
    setup() {
        this.state = proxy({ query: "" });
        onMounted(() => this.inputRef()?.focus());
    }

    get filteredMembers() {
        const query = this.state.query.trim().toLowerCase();
        const members = query
            ? this.props.members.filter(
                  (member) =>
                      member.name?.toLowerCase().includes(query) ||
                      member.code?.toLowerCase().includes(query)
              )
            : this.props.members;
        return members.slice(0, MAX_RESULTS);
    }

    select(member) {
        this.props.getPayload(member);
        this.props.close();
    }

    removeProgram() {
        this.props.getPayload(false);
        this.props.close();
    }
}
