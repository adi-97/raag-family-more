import { html } from "../lib.js";
import { memberActions, memberForms, membersCard } from "./members.js";

export default {
  id: "family",
  label: "Family",
  render(ctx) {
    return html`<div class="grid">${membersCard(ctx)}</div>`;
  },
  actions: {
    ...memberActions,
    status(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}`, { method: "PATCH", body: { status: d.status, paused_until: null } }), ctx.tr(d.status === "paused" ? "Calls paused." : "Calls resumed."));
    },
  },
  forms: { ...memberForms },
};
