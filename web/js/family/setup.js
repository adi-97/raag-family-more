import { html, join } from "../lib.js";

const HIDE_KEY = "raagSetupHidden";

function steps(ctx) {
  const elder = ctx.members("elder")[0];
  const smartphone = elder?.device_type === "smartphone";
  return [
    { done: Boolean(elder), text: ctx.tr("Add {elder} under Family"), href: "/family/family" },
    { done: (ctx.data.upcoming ?? []).length > 0, text: ctx.tr("Add a medicine or reminder"), href: "/family/medical" },
    { done: elder?.consent_status === "given", text: ctx.tr("Place the consent call, so {elder} agrees to the calls"), href: "/family/calls" },
    { done: (ctx.data.clips ?? []).length > 0, text: ctx.tr("Record a message from the grandkids for her calls"), href: "/family/messages" },
    ...(smartphone ? [{ done: Boolean(ctx.prefs().elders?.[elder.id]?.ring_app), text: ctx.tr("Open her page on her phone and let calls ring there"), href: "/family/settings" }] : []),
  ];
}

export function setupCard(ctx) {
  if (!ctx.data || localStorage.getItem(`${HIDE_KEY}:${ctx.familyId}`) === "1") return "";
  const list = steps(ctx);
  const left = list.filter((s) => !s.done).length;
  if (!left) return "";
  return html`<div class="card setup-card">
    <h2>🧭 ${ctx.tr("Getting started")} <small>${ctx.tr("{n} of {total} done", { n: list.length - left, total: list.length })}</small></h2>
    <ol class="setup-steps">${join(list.map((s) => html`<li class="${s.done ? "done" : ""}"><span aria-hidden="true">${s.done ? "✅" : "⬜"}</span> ${s.done ? s.text : html`<a href="${s.href}" data-tab="${s.href.split("/").pop()}">${s.text}</a>`}</li>`))}</ol>
    <div class="actions"><button type="button" class="btn sm primary" data-action="talk-setup-open">🗣️ ${ctx.tr("Set up by talking")}</button><button type="button" class="btn sm" data-action="hide-setup">${ctx.tr("Hide")}</button></div>
  </div>`;
}

export const setupActions = {
  "hide-setup"(ctx) {
    localStorage.setItem(`${HIDE_KEY}:${ctx.familyId}`, "1");
    ctx.render();
  },
};
