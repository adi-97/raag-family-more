import { fill, html } from "../lib.js";

export function closenessFor(ctx, elderId) {
  const section = ctx.data.closeness;
  const rows = Array.isArray(section) ? section : section?.elders ?? [];
  return rows.find((r) => r.elder_id === elderId) ?? {};
}

export function starterText(ctx, closeness) {
  const story = closeness.starter;
  if (!story) return "";
  const foreign = story.language?.slice(0, 2) !== ctx.lang.slice(0, 2);
  return (foreign && story.translated_text) || story.text;
}

export function callButton(ctx, elder, phone, primary = true) {
  const cls = `btn ${primary ? "primary" : "ok"}`;
  return phone
    ? html`<a class="${cls}" href="tel:${phone}" data-action="logcall" data-member="${elder.id}">📞 ${ctx.tr("Call & Log")}</a>`
    : html`<button class="${cls}" data-action="logcall" data-member="${elder.id}">📞 ${ctx.tr("Call & Log")}</button>`;
}

export function nudge(ctx, elder) {
  const c = closenessFor(ctx, elder.id);
  if (!c.nudge_due) return "";
  const name = elder.form_of_address || elder.name;
  const title = c.last_real_conversation_days == null ? fill(ctx.tr("You haven't called {name} yet"), { name }) : fill(ctx.tr("You haven't called {name} in {n} days"), { name, n: c.last_real_conversation_days });
  const starter = starterText(ctx, c);
  return html`
    <div class="row nudge">
      <div class="main"><strong>${title}</strong>${starter ? html`<small>${ctx.tr("Start with")}: ${starter}</small>` : ""}</div>
      <div class="side">${callButton(ctx, elder, c.phone ?? elder.phone)}</div>
    </div>`;
}

export const nudgeActions = {
  logcall(ctx, d) {
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/conversations`, { method: "POST", body: { elder_id: Number(d.member), with_member_id: ctx.owner()?.id, kind: "call" } }), ctx.tr("Logged your call. Thank you for calling."));
  },
};
