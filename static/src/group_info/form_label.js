/** @odoo-module */
// User form, Access Rights tab: an (i) next to each access right with a plain-text
// explanation of what it gives (res.users.fields_get sends it as `jin_info`).
// Odoo's own "?" (debug mode) is left as it is.
import { patch } from "@web/core/utils/patch";
import { FormLabel } from "@web/views/form/form_label";

patch(FormLabel.prototype, {
    get jinInfo() {
        const { record, fieldName } = this.props;
        if (!record || record.resModel !== "res.users") {
            return "";
        }
        return (record.fields[fieldName] && record.fields[fieldName].jin_info) || "";
    },
    get jinInfoTooltip() {
        return JSON.stringify({ text: this.jinInfo });
    },
});
