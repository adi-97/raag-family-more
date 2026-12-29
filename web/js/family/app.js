import { $, AUTH_TOKEN_KEY, api, fill, html, istDate, join, toast, wireMenus } from "../lib.js";
import { UI_LANGS, parentWord, pickerOptions, storedLanguage } from "../languages.js";
import { KEYED, translated } from "./catalog.js";
import { localize } from "./localize.js";
import { retellTour } from "../tour.js";
import { watchReturns } from "./handoff.js";
import { clock, dayText } from "./ui.js";
import activity from "./activity.js";
import home from "./home.js";
import today from "./today.js";
import calls from "./calls.js";
import reminders from "./reminders.js";
import medical from "./medical.js";
import medicines from "./medicines.js";
import records from "./records.js";
import bills from "./bills.js";
import expenses from "./expenses.js";
import orders from "./orders.js";
import people from "./people.js";
import messages from "./messages.js";
import stories from "./stories.js";
import applinks from "./applinks.js";
import users from "./users.js";
import kids from "./kids.js";
import pets from "./pets.js";
import settings from "./settings.js";
import guide from "./guide.js";
import { mountAssist } from "./assist.js";
import { askOnce, checkUrgent } from "./alarm.js";
import { applyTheme, chooseTheme, fillPicker, setThemeDefaults, wearClasses } from "../themes.js";

const keyedStrings = (lang) => Object.fromEntries(Object.entries(KEYED).map(([k, en]) => [k, translated(en, lang)]));

const TABS = [home, activity, today, calls, reminders, medical, medicines, records, bills, expenses, orders, people, messages, stories, applinks, users, kids, pets, settings, guide];
const POLL_MS = 3000;
const IDLE_POLL_MS = 15000;
const ENTER_MS = 1400;
const TAB_ICONS = {
  home: "🏡",
  activity: "💬",
  today: "☀️",
  calls: "📞",
  reminders: "⏰",
  medical: "🩺",
  medicines: "💊",
  records: "📄",
  bills: "🧾",
  expenses: "💰",
  orders: "🛒",
  family: "👪",
  messages: "📬",
  stories: "📖",
  applinks: "🔗",
  users: "🔐",
  kids: "🧒",
  pets: "🐾",
  settings: "⚙️",
  guide: "🧭",
};
const TAB_DESC = {
  today: "Daily check-in, open alerts and calendar",
  calls: "Phone simulator, call history and family call tracker",
  reminders: "Daily schedules across phone calls and notifications",
  activity: "Calls, updates and notes from the whole family",
  pets: "Feeding, walks, vet visits and plant watering",
  medical: "Health profile, readings and doctor visits",
  medicines: "Every medicine with its times, tablet count and refills",
  records: "Prescriptions and lab reports, with what they say",
  guide: "How to do each thing in Raag",
  bills: "Household utility bills, due dates and quick payment links",
  expenses: "Monthly household and care spending by category",
  orders: "Requests from parents and orders to trusted local shops",
  applinks: "Preferred apps and websites for bills and doctor bookings",
  family: "Family members, their languages, numbers and time zones",
  messages: "Messages from {elder}, postcards to her and notes for her calls",
  stories: "Stories, memories and recipes she told, and what she enjoyed",
  kids: "Games, riddles, stories and questions for grandparents",
  users: "Account sign-in, caregiver invites and permissions",
  settings: "Names, nicknames and colour themes for every screen",
};
const SECTIONS = [
  { id: "home", icon: "🏡", label: "Home", tabs: [home, today] },
  { id: "health", icon: "🩺", label: "Health", tabs: [medicines, records, medical] },
  { id: "calls", icon: "📞", label: "Calls", tabs: [calls, activity, reminders] },
  { id: "money", icon: "💰", label: "Money", tabs: [bills, expenses, orders] },
  { id: "family", icon: "👪", label: "Family", tabs: [people, messages, stories, kids, pets, applinks] },
];
const MENU_TABS = [guide, users, settings];
const PILL = {
  home: "Home",
  today: "Today",
  medicines: "Medicines",
  records: "Papers",
  medical: "Readings",
  calls: "Calls",
  activity: "Family activity",
  reminders: "Reminders",
  bills: "Bills",
  expenses: "Expenses",
  orders: "Orders",
  family: "People",
  messages: "Messages",
  stories: "Stories",
  kids: "Kids",
  pets: "Pets",
  applinks: "Apps",
};
const sectionOf = (tab) => SECTIONS.find((sec) => sec.tabs.includes(tab));
const LANG_KEY = "familyLang";
const CLOCK_OPEN_KEY = "demoClockOpen";

function resolveRoute() {
  const hashId = location.hash.slice(1);
  if (hashId) {
    const byHash = TABS.find((t) => t.id === hashId);
    if (byHash) return byHash;
  }
  const parts = location.pathname.replace(/\/+$/, "").split("/").filter(Boolean);
  if (parts[0] === "family" && parts[1]) {
    const byPath = TABS.find((t) => t.id === parts[1]);
    if (byPath) return byPath;
  }
  return home;
}

const routeUrl = (tab) => (tab === home ? "/family" : `/family/${tab.id}`);

const ctx = {
  familyId: Number(localStorage.getItem("familyId")) || null,
  data: null,
  nowIst: null,
  isPast(at) {
    return new Date(at) < new Date(ctx.nowIst);
  },
  extra: {},
  lang: storedLanguage(LANG_KEY),
  tab: resolveRoute(),
  clockOpen: localStorage.getItem(CLOCK_OPEN_KEY) === "1",
  api,
  toast,
  editing: null,
  confirming: null,
  sections: SECTIONS,
  pill: (tab) => ctx.tr(PILL[tab.id] ?? tab.label),
  tabIcons: TAB_ICONS,
  tabDesc: TAB_DESC,
  go: (id) => navigateTo(TABS.find((t) => t.id === id)),
  refresh: () => refresh(true),
  render: () => renderPage(true),
  dress: () => dressPage(),
  memberName(id) {
    const m = ctx.data?.members.find((x) => x.id === id);
    return m ? m.form_of_address || m.name : "";
  },
  members(...roles) {
    const all = ctx.data?.members ?? [];
    return roles.length ? roles.flatMap((role) => all.filter((m) => m.role === role)) : all;
  },
  todayIst() {
    return istDate(ctx.nowIst);
  },
  owner() {
    return ctx.members("me")[0];
  },
  prefs() {
    return ctx.data?.settings ?? {};
  },
  elderName() {
    const elder = ctx.members("elder")[0];
    return elder ? elder.form_of_address || elder.name : parentWord(ctx.lang);
  },
  say(text, vars = {}) {
    return fill(text, { elder: ctx.elderName(), assistant: ctx.prefs().assistant_name || "Sneham", ...vars });
  },
  tr(text, vars = {}) {
    return ctx.say(translated(text, ctx.lang), vars);
  },
  count(n, one, many) {
    return ctx.tr(n === 1 ? one : many, { n });
  },
  needTexts: {},
  free(text) {
    return ctx.needTexts[ctx.lang]?.byText?.[text] ?? text;
  },
  local(text) {
    return localize(text, ctx.lang, ctx.free);
  },
  needText(need) {
    return ctx.needTexts[ctx.lang]?.byId?.[need.id] ?? need.text;
  },
};
ctx.t = keyedStrings(ctx.lang);
window.__raagCtx = ctx;
wireMenus();
function dressPage() {
  const classes = ctx.tab.themeClasses?.(ctx);
  $("#theme").hidden = Boolean(classes);
  if (classes) wearClasses(classes);
  else applyTheme("family");
}

dressPage();
fillPicker($("#theme"), "family", ctx.lang);
$("#theme").addEventListener("change", (ev) => {
  chooseTheme("family", ev.target.value);
  dressPage();
});
const syncAssist = mountAssist(ctx, (id) => navigateTo(TABS.find((t) => t.id === id)));

if (location.hash) {
  history.replaceState(null, "", routeUrl(ctx.tab));
}

const painted = new Map();
let settleTimer = 0;

function paint(el, markup) {
  if (!el) return;
  const text = String(markup);
  if (painted.get(el) === text) return;
  painted.set(el, text);
  const drafts = [...el.querySelectorAll("[data-keep]")].map((input) => ({ key: input.dataset.keep, value: input.value, focused: input === document.activeElement, at: input.selectionStart }));
  el.innerHTML = text;
  for (const { key, value, focused, at } of drafts) {
    const input = el.querySelector(`[data-keep="${key}"]`);
    if (!input) continue;
    input.value = value;
    if (!focused) continue;
    input.focus({ preventScroll: true });
    input.setSelectionRange(at, at);
  }
}

function isBusy() {
  const active = document.activeElement;
  return Boolean(active && $("#page").contains(active) && active.matches("input, select, textarea")) || Boolean($("#page form[data-dirty]"));
}

function renderSectionBanner() {
  const bar = $("#subbar");
  const onSection = Boolean(ctx.tab !== home && ((ctx.familyId && ctx.data) || ctx.tab.allowAnonymous));
  if (!onSection) {
    bar.hidden = true;
    return;
  }
  bar.hidden = false;
  const sec = sectionOf(ctx.tab);
  const pills = sec && sec.tabs.length > 1
    ? html`<nav class="sub-pills" aria-label="${ctx.tr(sec.label)}">${join(
        sec.tabs.map((t) => html`<a class="sub-pill ${t === ctx.tab ? "on" : ""}" href="${routeUrl(t)}" data-tab="${t.id}" ${t === ctx.tab ? 'aria-current="page"' : ""}>${ctx.pill(t)}</a>`),
      )}</nav>`
    : "";
  paint(
    $("#subnav"),
    html`
      <div class="sec-head-left">
        <div class="sec-title-block">
          <h2><span aria-hidden="true">${TAB_ICONS[ctx.tab.id] ?? ""}</span> ${ctx.t[ctx.tab.id] ?? ctx.tr(ctx.tab.label)}</h2>
          <p>${ctx.tr(TAB_DESC[ctx.tab.id] ?? "")}</p>
        </div>
      </div>
      ${pills}`,
  );
}

function renderSectionBar() {
  const bar = $("#section-bar");
  if (!bar) return;
  bar.hidden = !(ctx.familyId && ctx.data);
  const current = sectionOf(ctx.tab);
  const inMenu = MENU_TABS.includes(ctx.tab);
  paint(
    bar,
    html`
      ${join(
        SECTIONS.map(
          (sec) => html`<a class="sec-btn ${sec === current ? "on" : ""}" href="${routeUrl(sec.tabs[0])}" data-tab="${sec.tabs[0].id}" ${sec === current ? 'aria-current="true"' : ""}><span aria-hidden="true">${sec.icon}</span><small>${ctx.tr(sec.label)}</small></a>`,
        ),
      )}
      <details class="menu sec-more"><summary class="sec-btn ${inMenu ? "on" : ""}"><span aria-hidden="true">☰</span><small>${ctx.tr("More")}</small></summary>
        <div class="menu-panel">
          ${join(MENU_TABS.map((t) => html`<a class="btn sm" href="${routeUrl(t)}" data-tab="${t.id}"><span aria-hidden="true">${TAB_ICONS[t.id]}</span> ${ctx.tr(t.label)}</a>`))}
        </div>
      </details>`,
  );
}

function welcomeScreen() {
  if (!ctx.authUser) {
    location.replace("/");
    return "";
  }
  return html`
    <div class="grid" style="gap:14px;justify-items:center">
      ${ctx.demoMode !== false ? html`<button class="btn sm" type="button" data-action="seed-now">✨ ${ctx.tr("Start demo family")}</button>` : ""}
    </div>`;
}

function renderPage(force = false, enter = false) {
  if (!force && isBusy()) return;
  const page = $("#page");
  const hasFamily = Boolean(ctx.familyId && ctx.data);
  const markup = !hasFamily && !ctx.tab.allowAnonymous
    ? welcomeScreen()
    : ctx.tab.load && !(ctx.tab.id in ctx.extra)
      ? html`<div class="grid"><div class="card skeleton" style="height:140px"></div><div class="card skeleton" style="height:220px"></div></div>`
      : ctx.tab.render(ctx);
  if (enter || !painted.has(page)) {
    page.classList.remove("enter");
    void page.offsetWidth;
    page.classList.add("enter");
    clearTimeout(settleTimer);
    settleTimer = setTimeout(() => page.classList.remove("enter"), ENTER_MS);
  }
  paint(page, markup);
  syncAssist();
}

function syncClockDrawer() {
  const bar = $("#clockbar");
  const toggle = $("#clock-toggle");
  if (!bar || !toggle || toggle.hidden) return;
  bar.hidden = !ctx.clockOpen;
  toggle.setAttribute("aria-expanded", String(ctx.clockOpen));
  toggle.classList.toggle("active", ctx.clockOpen);
}

function renderChrome() {
  document.documentElement.lang = ctx.lang.slice(0, 2);
  document.querySelectorAll("[data-t]").forEach((el) => {
    if (el.id !== "family-label" || !ctx.data) el.textContent = el.dataset.t === "title" && ctx.prefs().hub_title ? `Raag · ${ctx.prefs().hub_title}` : ctx.t[el.dataset.t];
  });
  $("#lang").innerHTML = pickerOptions(ctx.lang);
  $("#lang").setAttribute("aria-label", ctx.tr("Language"));
  document.querySelectorAll("[data-tr]").forEach((el) => {
    el.textContent = ctx.tr(el.dataset.tr);
  });
  document.querySelectorAll("[data-tr-aria]").forEach((el) => el.setAttribute("aria-label", ctx.tr(el.dataset.trAria)));
  document.querySelectorAll("[data-tr-title]").forEach((el) => el.setAttribute("title", ctx.tr(el.dataset.trTitle)));
  syncClockDrawer();
}

function renderHeader() {
  const accBtn = $("#account-btn");
  if (accBtn) {
    accBtn.textContent = ctx.authUser ? `👤 ${ctx.authUser.name}` : `🔐 ${ctx.tr("Sign in")}`;
  }
  $("#signout").hidden = !ctx.authUser;
  const topUser = $("#top-user");
  if (topUser) {
    topUser.hidden = !ctx.authUser;
    if (ctx.authUser) $("#top-username").textContent = `👤 ${ctx.authUser.name}`;
  }
  const d = ctx.data;
  const her = d?.members?.find((m) => m.role === "elder");
  const herScreen = $("#elder-screen");
  if (herScreen) {
    herScreen.hidden = !her;
    if (her) {
      herScreen.href = her.link_token ? `/link/${her.link_token}` : "/elder";
      $("#elder-screen-label").textContent = ctx.tr("{name}'s screen →", { name: her.form_of_address || her.name });
    }
  }
  const seedBtn = $("#seed");
  if (!d) {
    if (seedBtn) seedBtn.textContent = ctx.tr("Start demo family");
    return;
  }
  if (seedBtn) seedBtn.textContent = `↻ ${ctx.tr("Reset demo")}`;
  syncPrefs();
  const adults = d.members.filter((m) => m.role !== "child").map((m) => m.form_of_address || m.name);
  const kids = d.members.filter((m) => m.role === "child").length;
  $("#family-label").textContent = `${adults.join(", ")}${kids ? ` · 🧒 ${kids}` : ""}`;
  const elder = d.members.find((m) => m.role === "elder" && m.link_token);
  if (elder) {
    localStorage.setItem("elderToken", elder.link_token);
  }
}

let prefsSeen = "";

function syncPrefs() {
  const seen = JSON.stringify(ctx.prefs());
  if (seen === prefsSeen) return;
  prefsSeen = seen;
  setThemeDefaults(ctx.prefs().themes);
  dressPage();
  fillPicker($("#theme"), "family", ctx.lang);
  renderChrome();
}

async function load() {
  const demoClock = await api("/v1/clock").catch(() => null);
  ctx.demoMode = Boolean(demoClock);
  ctx.clockLocked = Boolean(demoClock?.locked);
  const seedEl = $("#seed");
  if (seedEl) seedEl.hidden = !ctx.demoMode;
  if (demoClock && demoClock.locked) {
    $("#clockbar").hidden = true;
    $("#clock-toggle").hidden = true;
  }
  if (demoClock) {
    ctx.nowIst = demoClock.now_ist;
    const formatted = `${dayText(istDate(demoClock.now_ist))}, ${clock(demoClock.now_ist)}`;
    $("#clock").textContent = formatted;
    $("#clock-pill").textContent = clock(demoClock.now_ist);
  } else {
    $("#clockbar").hidden = true;
    $("#clock-toggle").hidden = true;
    ctx.nowIst = new Date().toISOString();
  }
  const token = localStorage.getItem(AUTH_TOKEN_KEY);
  if (token && !ctx.authUser) {
    const meRes = await api("/v1/auth/me").catch(() => null);
    if (meRes?.user) {
      ctx.authUser = meRes.user;
      if (!ctx.familyId && meRes.user.families?.[0]?.family_id) {
        ctx.familyId = meRes.user.families[0].family_id;
        localStorage.setItem("familyId", String(ctx.familyId));
      }
    } else {
      localStorage.removeItem(AUTH_TOKEN_KEY);
    }
  }
  const tab = ctx.tab;
  if (ctx.familyId) {
    try {
      ctx.data = await api(`/v1/families/${ctx.familyId}/dashboard`);
    } catch (err) {
      ctx.data = null;
      if (String(err.message).includes("not found") || !localStorage.getItem(AUTH_TOKEN_KEY)) {
        localStorage.removeItem("familyId");
        ctx.familyId = null;
      }
    }
  } else {
    ctx.data = null;
  }
  if (tab.load && (ctx.familyId || tab.allowAnonymous)) {
    ctx.extra[tab.id] = await tab.load(ctx).catch(() => ({}));
  }
}

async function loadNeedTexts() {
  const needs = ctx.data?.orders?.needs ?? [];
  if (!ctx.familyId || ctx.lang === UI_LANGS[0] || !needs.length) return false;
  const known = ctx.needTexts[ctx.lang];
  if (known && needs.every((n) => n.id in known.seen)) return false;
  const got = await api(`/v1/families/${ctx.familyId}/needs/in/${ctx.lang}`).catch(() => null);
  if (!got) return false;
  const byId = got.texts ?? {};
  const byText = Object.fromEntries(needs.filter((n) => byId[n.id]).map((n) => [n.text, byId[n.id]]));
  ctx.needTexts[ctx.lang] = { byId, byText, seen: Object.fromEntries(needs.map((n) => [n.id, true])) };
  return true;
}

let chain = Promise.resolve();
let pending = 0;

function refresh(force = false) {
  if (!force && pending) return chain;
  pending += 1;
  chain = chain
    .then(() => load())
    .then(() => {
      dressPage();
      renderHeader();
      renderSectionBanner();
      renderSectionBar();
      renderPage(force);
      checkUrgent(ctx);
      loadNeedTexts().then((changed) => changed && renderPage());
    })
    .catch(() => {})
    .finally(() => {
      pending -= 1;
    });
  return chain;
}

async function moveClock(target) {
  await api("/v1/clock", { method: "POST", body: { at: target.toISOString() } });
  await api("/v1/tick", { method: "POST" });
  delete ctx.extra.home;
  delete ctx.extra.calls;
  delete ctx.extra.medicines;
}

function jumpTo(hhmm) {
  let target = new Date(`${istDate(ctx.nowIst)}T${hhmm}:00+05:30`);
  if (target <= new Date(ctx.nowIst)) target = new Date(target.getTime() + 86400000);
  return moveClock(target);
}

async function run(fn, ok, button) {
  button?.classList.add("busy");
  try {
    await fn();
    if (ok) toast(ok);
    clearDirty();
    delete ctx.extra.home;
    delete ctx.extra.medicines;
    await refresh(true);
  } catch (err) {
    toast(err.message);
  } finally {
    button?.classList.remove("busy");
  }
}
ctx.run = run;

function clearDirty() {
  document.querySelectorAll("#page form[data-dirty]").forEach((f) => f.removeAttribute("data-dirty"));
}

function navigateTo(tab, push = true) {
  if (!tab) return;
  if (tab === ctx.tab) {
    window.scrollTo({ top: 0, behavior: "smooth" });
    return;
  }
  if (tab.id !== "orders") ctx.orderPrefill = null;
  ctx.tab = tab;
  ctx.editing = null;
  ctx.confirming = null;
  if (push) history.pushState(null, "", routeUrl(tab));
  window.scrollTo({ top: 0, behavior: "instant" });
  clearDirty();
  dressPage();
  renderSectionBanner();
  renderSectionBar();
  renderPage(true, true);
  refresh(true);
}

async function seedDemo(button) {
  return run(async () => {
    const day = istDate(ctx.nowIst);
    if (!ctx.clockLocked) await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } });
    const res = await api("/v1/demo/seed", { method: "POST" });
    ctx.familyId = res.id;
    ctx.extra = {};
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" });
  }, `${ctx.tr("Demo family ready.")} ${clock("2000-01-01T08:55")}`, button);
}

$("#clock-toggle")?.addEventListener("click", () => {
  ctx.clockOpen = !ctx.clockOpen;
  localStorage.setItem(CLOCK_OPEN_KEY, ctx.clockOpen ? "1" : "0");
  syncClockDrawer();
});

document.addEventListener("click", (ev) => {
  const navHome = ev.target.closest("[data-nav='home']");
  if (navHome && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    return navigateTo(home);
  }
  const tabEl = ev.target.closest("[data-tab]");
  if (tabEl && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    return navigateTo(TABS.find((t) => t.id === tabEl.dataset.tab));
  }
  const b = ev.target.closest("button, a[data-action]");
  if (!b) return;
  if (b.dataset.action === "seed-now") return seedDemo(b);
  if (b.id === "signout" || b.id === "top-signout") return users.actions["auth-logout"](ctx, b.dataset, b);
  if (b.dataset.jump) return run(() => jumpTo(b.dataset.jump), null, b);
  if (b.dataset.add) return run(() => moveClock(new Date(new Date(ctx.nowIst).getTime() + Number(b.dataset.add) * 60000)), null, b);
  const action = b.dataset.action && (ctx.tab.actions?.[b.dataset.action] ?? users.actions?.[b.dataset.action]);
  if (action) action(ctx, b.dataset, b);
});

document.addEventListener("change", (ev) => {
  const key = ev.target.dataset?.sets;
  const form = key && ev.target.closest("form");
  if (form) form.dataset[key] = ev.target.value;
});

document.addEventListener("input", (ev) => {
  const form = ev.target.closest("#page form");
  if (form) form.dataset.dirty = "1";
});

document.addEventListener("submit", (ev) => {
  const form = ev.target.closest("#page form");
  const handler = form && (ctx.tab.forms?.[form.dataset.form] ?? users.forms?.[form.dataset.form]);
  if (!handler) return;
  ev.preventDefault();
  handler(ctx, new FormData(form), form);
});

function setLanguage(lang) {
  if (!lang || lang === ctx.lang) return;
  ctx.lang = lang;
  $("#lang").value = lang;
  fillPicker($("#theme"), "family", ctx.lang);
  ctx.t = keyedStrings(ctx.lang);
  localStorage.setItem(LANG_KEY, ctx.lang);
  renderChrome();
  renderHeader();
  renderSectionBanner();
  renderSectionBar();
  renderPage(true);
  retellTour(lang);
  loadNeedTexts().then((changed) => changed && renderPage(true));
}
ctx.setLanguage = setLanguage;

$("#lang").addEventListener("change", (ev) => setLanguage(ev.target.value));

$("#seed").addEventListener("click", (ev) => seedDemo(ev.currentTarget));

$("#real-time").addEventListener("click", (ev) =>
  run(async () => {
    await api("/v1/clock/reset", { method: "POST" });
    await api("/v1/tick", { method: "POST" });
  }, null, ev.currentTarget),
);

window.addEventListener("popstate", () => navigateTo(resolveRoute(), false));
window.addEventListener("hashchange", () => navigateTo(resolveRoute(), false));

renderChrome();
renderSectionBanner();
const checkReturns = watchReturns(ctx);
refresh(true).then(checkReturns);
(function poll() {
  setTimeout(() => {
    if (!document.hidden) refresh();
    poll();
  }, ctx.tab === calls ? POLL_MS : IDLE_POLL_MS);
})();
document.addEventListener("click", askOnce, { once: true });
