import { html, istDate, join } from "../lib.js";
import { dayText } from "./ui.js";

const views = new Map();
const viewKey = (ctx, page) => `${ctx.familyId}:${page}`;

function viewOf(ctx, page) {
  const key = viewKey(ctx, page);
  if (!views.has(key)) views.set(key, { section: null, open: new Set() });
  return views.get(key);
}

export function openSection(ctx, page, sections) {
  const { section } = viewOf(ctx, page);
  return sections.find((s) => s.id === section) ?? sections[0];
}

export function sectionTabs(ctx, page, sections) {
  const open = openSection(ctx, page, sections);
  return html`<nav class="page-tabs" aria-label="${ctx.tr("Sections")}">${join(
    sections.map((s) => html`<button type="button" class="page-tab ${s === open ? "on" : ""}" aria-pressed="${s === open}" data-action="open-section" data-page="${page}" data-section="${s.id}"><span aria-hidden="true">${s.icon}</span> <span class="page-tab-name">${ctx.tr(s.label)}${s.count ? html` <small>${s.count}</small>` : ""}</span></button>`),
  )}</nav>`;
}

export function foldedRows(ctx, page, id, items, row, max) {
  const open = viewOf(ctx, page).open.has(id);
  const extra = items.length - max;
  return html`<ul class="rows">${join((open ? items : items.slice(0, max)).map(row))}</ul>
    ${extra > 0 ? html`<button type="button" class="btn sm fold-more" aria-expanded="${open}" data-action="fold" data-page="${page}" data-fold="${id}">${open ? ctx.tr("Show less") : ctx.tr("Show {n} more", { n: extra })}</button>` : ""}`;
}

export function byDay(ctx, items, at) {
  const days = new Map();
  for (const item of items) {
    const day = istDate(at(item));
    if (!days.has(day)) days.set(day, []);
    days.get(day).push(item);
  }
  return [...days].map(([day, rows]) => ({ day, label: dayText(day, ctx.todayIst()), rows }));
}

export const dayGroups = (ctx, items, at, row) => join(
  byDay(ctx, items, at).map((g) => html`<section class="day-group"><h3>${g.label}</h3><ul class="rows">${join(g.rows.map(row))}</ul></section>`),
);

export const sectionActions = {
  "open-section"(ctx, d) {
    viewOf(ctx, d.page).section = d.section;
    ctx.editing = null;
    ctx.confirming = null;
    ctx.render();
  },
  fold(ctx, d) {
    const { open } = viewOf(ctx, d.page);
    if (!open.delete(d.fold)) open.add(d.fold);
    ctx.render();
  },
};
