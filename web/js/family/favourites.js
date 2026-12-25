import { html, join } from "../lib.js";
import { empty } from "./ui.js";

const KINDS = [["song", "🎵 Song"], ["bhajan", "🪔 Bhajan"], ["story", "📖 Story / audiobook"], ["series", "📺 Series"], ["radio", "📻 Radio"], ["other", "⭐ Other"]];
const ICON = Object.fromEntries(KINDS.map(([k, label]) => [k, label.split(" ")[0]]));

const base = (ctx) => `/v1/families/${ctx.familyId}/favourites`;

function row(item, i, count) {
  const how = item.video_id ? "Plays on her page" : "Opens YouTube";
  return html`<li class="row"><div class="main"><strong>${ICON[item.kind] ?? "⭐"} ${item.title}</strong><small>${how}</small></div><div class="side">
    <button class="btn sm icon" data-action="fav-move" data-id="${item.id}" data-to="${i - 1}" ${i === 0 ? "disabled" : ""} aria-label="Move up">↑</button>
    <button class="btn sm icon" data-action="fav-move" data-id="${item.id}" data-to="${i + 1}" ${i === count - 1 ? "disabled" : ""} aria-label="Move down">↓</button>
    <button class="btn sm icon" data-action="fav-remove" data-id="${item.id}" aria-label="Remove">✕</button></div></li>`;
}

function elderBlock(elder) {
  const list = elder.items.length ? html`<ul class="list">${join(elder.items.map((item, i) => row(item, i, elder.items.length)))}</ul>` : empty(`Nothing yet. Add ${elder.name}'s first favourite below.`);
  return html`<h3>${elder.name}</h3>${list}
    <form class="form" data-form="fav-add">
      <input type="hidden" name="elder_id" value="${elder.elder_id}">
      <label class="field">Kind<select name="kind">${join(KINDS.map(([k, label]) => html`<option value="${k}">${label}</option>`))}</select></label>
      <label class="field">Name<input name="title" required maxlength="120" placeholder="Kurai Ondrum Illai · M.S. Subbulakshmi"></label>
      <label class="field full">YouTube link (optional)<input name="url" type="url" maxlength="400" placeholder="https://youtu.be/… · leave empty to search by name"></label>
      <div class="actions"><button class="btn primary sm">Add favourite</button></div>
    </form>`;
}

export function favouritesCard(ctx) {
  const elders = ctx.data.favourites ?? [];
  if (!elders.length) return "";
  return html`<div class="card"><h2>Favourite songs &amp; shows <small>Old songs, bhajans, stories and serials she can play with one tap</small></h2>${join(elders.map(elderBlock))}</div>`;
}

export const favouriteActions = {
  "fav-move"(ctx, d) {
    ctx.run(() => ctx.api(`${base(ctx)}/${d.id}/move`, { method: "POST", body: { position: Number(d.to) } }), null);
  },
  "fav-remove"(ctx, d) {
    ctx.run(() => ctx.api(`${base(ctx)}/${d.id}`, { method: "DELETE" }), "Removed.");
  },
};

export const favouriteForms = {
  "fav-add"(ctx, f) {
    const body = { elder_id: Number(f.get("elder_id")), kind: f.get("kind"), title: String(f.get("title") || "").trim(), url: String(f.get("url") || "").trim() || null };
    ctx.run(() => ctx.api(base(ctx), { method: "POST", body }), "Added to her favourites.");
  },
};
