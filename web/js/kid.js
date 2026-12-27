import { $, api, fill, toast } from "./lib.js";
import { storedLanguage } from "./languages.js";
import { KEYED, translated } from "./family/catalog.js";
import { applyTheme, wearClasses } from "./themes.js";
import kids from "./family/kids.js";

const keyed = (lang) => Object.fromEntries(Object.entries(KEYED).map(([k, en]) => [k, translated(en, lang)]));
const token = location.pathname.split("/").filter(Boolean)[1] ?? "";
let view = null;

const ctx = {
  familyId: null,
  data: null,
  extra: {},
  tab: { id: "kids" },
  nowIst: new Date().toISOString(),
  lang: storedLanguage("familyLang"),
  api,
  toast,
  members(...roles) {
    const all = ctx.data?.members ?? [];
    return roles.length ? all.filter((m) => roles.includes(m.role)) : all;
  },
  prefs: () => ctx.data?.settings ?? {},
  elderName: () => (view?.elder ? view.elder.form_of_address || view.elder.name : ""),
  say: (text, vars = {}) => fill(text, { elder: ctx.elderName(), assistant: ctx.prefs().assistant_name || "Sneham", ...vars }),
  tr: (text, vars = {}) => ctx.say(translated(text, ctx.lang), vars),
  count: (n, one, many) => ctx.tr(n === 1 ? one : many, { n }),
  render: () => paint(),
  dress: () => dress(),
  refresh: () => load(),
  async run(fn, ok, button) {
    button?.classList.add("busy");
    try {
      await fn();
      if (ok) toast(ok);
      await load();
    } catch (err) {
      toast(err.message);
    } finally {
      button?.classList.remove("busy");
    }
  },
};

function dress() {
  const classes = kids.themeClasses?.(ctx);
  if (classes) wearClasses(classes);
  else applyTheme("family");
}

function paint() {
  $("#page").innerHTML = String(kids.render(ctx));
}

async function load() {
  const clock = await api("/v1/clock").catch(() => null);
  ctx.nowIst = clock?.now_ist ?? new Date().toISOString();
  ctx.extra.kids = await kids.load(ctx);
  dress();
  paint();
}

async function start() {
  view = await api(`/v1/kid/${token}`).catch(() => null);
  if (!view) {
    localStorage.removeItem("raag.paired");
    location.replace("/login/kid");
    return;
  }
  localStorage.setItem("raag.paired", location.pathname);
  ctx.familyId = view.family_id;
  ctx.lang = storedLanguage("familyLang", view.language);
  ctx.t = keyed(ctx.lang);
  ctx.data = { members: [view.child], settings: view.settings };
  await load();
}

document.addEventListener("click", (ev) => {
  const b = ev.target.closest("button, a[data-action]");
  const action = b?.dataset.action && kids.actions?.[b.dataset.action];
  if (action) {
    ev.preventDefault();
    action(ctx, b.dataset, b);
  }
});

document.addEventListener("submit", (ev) => {
  const form = ev.target.closest("#page form");
  const handler = form && kids.forms?.[form.dataset.form];
  if (!handler) return;
  ev.preventDefault();
  handler(ctx, new FormData(form), form);
});

start();
