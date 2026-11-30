/** @odoo-module **/
/**
 * Forbidden page: shown instead of Odoo's access-error dialog when the user opens a page
 * (copied link, menu, URL, first load) that they have no access to.
 *
 * - jin_navigation_tracker service: remembers when the user last navigated (page load,
 *   URL change, action / view switch).
 * - error handler (sequence 90, before Odoo's RPC error dialog at 97): an AccessError that
 *   arrives while nothing is displayed yet or right after a navigation opens the
 *   "jinasena_forbidden_page" client action. Access errors on buttons in the middle of
 *   work keep Odoo's normal dialog.
 */
import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { RPCError } from "@web/core/network/rpc_service";
import { UncaughtPromiseError } from "@web/core/errors/error_service";
import { session } from "@web/session";

const ACCESS_ERRORS = new Set(["odoo.exceptions.AccessError"]);
// message of the AccessError raised by controllers/action.py for an app not ticked
const APP_DENIED = "You are not allowed to open this app.";
const NAVIGATION_WINDOW_MS = 5000;
const tracker = { last: Date.now() };

const navigationTrackerService = {
    dependencies: ["action"],
    start(env, { action }) {
        const mark = () => {
            tracker.last = Date.now();
        };
        env.bus.addEventListener("ROUTE_CHANGE", mark);
        // The server refused developer mode for this user (?debug=1 without "Developer
        // Mode Allowed"): show the forbidden page once the web client is up.
        if (session.jin_debug_denied) {
            // WEB_CLIENT_READY fires while the first screen is still loading (webclient.js
            // does not await loadRouterState), which would replace this page: wait until
            // the first screen is displayed, then show the page once.
            let shown = false;
            const show = () => {
                if (shown) {
                    return;
                }
                shown = true;
                env.bus.removeEventListener("ACTION_MANAGER:UI-UPDATED", show);
                action.doAction(
                    {
                        type: "ir.actions.client",
                        tag: "jinasena_forbidden_page",
                        name: "Forbidden page",
                        params: { reason: "debug" },
                    },
                    { clearBreadcrumbs: true }
                );
            };
            env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", show);
        }
        for (const name of ["doAction", "switchView", "loadState"]) {
            const original = action[name];
            if (typeof original === "function") {
                action[name] = function (...args) {
                    mark();
                    return original.apply(this, args);
                };
            }
        }
    },
};
registry.category("services").add("jin_navigation_tracker", navigationTrackerService);

function forbiddenPageHandler(env, error, originalError) {
    if (!(error instanceof UncaughtPromiseError) || !(originalError instanceof RPCError)) {
        return false;
    }
    if (!ACCESS_ERRORS.has(originalError.exceptionName)) {
        return false;
    }
    const action = env.services.action;
    const serverMessage = (originalError.data && originalError.data.message) || "";
    if (serverMessage.startsWith(APP_DENIED)) {
        // Apps Access: an app the user is not ticked for -> back to the App page
        // (home screen, showing only the apps they may use) with a short notice
        if (error.unhandledRejectionEvent) {
            error.unhandledRejectionEvent.preventDefault();
        }
        env.services.notification.add("You don't have access to that app.", { type: "warning" });
        action.doAction("menu", { clearBreadcrumbs: true }).catch(() => window.location.assign("/web"));
        return true;
    }
    const nothingShown = !action.currentController;
    const justNavigated = Date.now() - tracker.last < NAVIGATION_WINDOW_MS;
    if (!nothingShown && !justNavigated) {
        return false;
    }
    if (error.unhandledRejectionEvent) {
        error.unhandledRejectionEvent.preventDefault();
    }
    action.doAction(
        {
            type: "ir.actions.client",
            tag: "jinasena_forbidden_page",
            name: "Forbidden page",
            params: { message: (originalError.data && originalError.data.message) || "" },
        },
        { clearBreadcrumbs: true }
    );
    return true;
}
registry.category("error_handlers").add("jinasenaForbiddenPage", forbiddenPageHandler, {
    sequence: 90,
});

export class JinasenaForbiddenPage extends Component {
    static template = "Jinasena_Access_Rights.ForbiddenPage";
    static props = ["*"];

    setup() {
        this.action = useService("action");
    }

    get message() {
        return (this.props.action && this.props.action.params && this.props.action.params.message) || "";
    }

    get isDebugRefused() {
        return Boolean(this.props.action && this.props.action.params && this.props.action.params.reason === "debug");
    }

    async goToApps() {
        // after a refused ?debug=1 the URL still asks for developer mode: reload without it
        if (/[?&#]debug=/.test(window.location.href)) {
            window.location.assign("/web#action=menu");
            return;
        }
        try {
            await this.action.doAction("menu", { clearBreadcrumbs: true });
        } catch {
            window.location.assign("/web");
        }
    }
}
registry.category("actions").add("jinasena_forbidden_page", JinasenaForbiddenPage);
