import { html } from "../lib.js";

const KEY = "handoff";
const MIN_AWAY_MS = 1500;
const kinds = {};

export function registerHandoff(type, spec) {
  kinds[type] = spec;
}

export function handOff(item, url) {
  sessionStorage.setItem(KEY, JSON.stringify({ ...item, at: Date.now() }));
  window.open(url, "_blank", "noopener");
}

const pending = () => JSON.parse(sessionStorage.getItem(KEY) || "null");

function box() {
  let el = document.getElementById("handoff");
  if (!el) {
    el = document.createElement("div");
    el.id = "handoff";
    el.className = "handoff";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-live", "polite");
    document.body.append(el);
  }
  return el;
}

function close() {
  sessionStorage.removeItem(KEY);
  box().classList.remove("show");
}

function checkReturn(ctx) {
  const item = pending();
  const spec = item && kinds[item.type];
  if (!spec || !ctx.data || Date.now() - item.at < MIN_AWAY_MS) return;
  const el = box();
  if (el.classList.contains("show")) return;
  el.innerHTML = html`
    <form class="handoff-card" data-handoff>
      <p class="q">${spec.question(item, ctx)}</p>
      ${spec.fields ? html`<div class="handoff-fields">${spec.fields(item, ctx)}</div>` : ""}
      <div class="handoff-actions">
        <button class="btn primary">${ctx.tr(spec.yes)}</button>
        <button type="button" class="btn" data-handoff-no>${ctx.tr(spec.no ?? "Not yet")}</button>
      </div>
    </form>`;
  el.classList.add("show");
  el.querySelector("[data-handoff-no]").onclick = close;
  el.querySelector("form").onsubmit = (ev) => {
    ev.preventDefault();
    const data = new FormData(ev.target);
    close();
    ctx.run(() => spec.confirm(ctx, item, data), spec.done && ctx.tr(spec.done));
  };
}

export function watchReturns(ctx) {
  const check = () => document.visibilityState === "visible" && checkReturn(ctx);
  window.addEventListener("focus", check);
  document.addEventListener("visibilitychange", check);
  return check;
}

