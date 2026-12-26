import { $, AUTH_TOKEN_KEY, api, dayLabel, fill, html, istDate, join, time12, toast, wireMenus } from "../lib.js";
import { parentWord, pickerOptions, storedLanguage } from "../languages.js";
import { familyStrings } from "./i18n.js";
import { translated } from "./catalog.js";
import { watchReturns } from "./handoff.js";
import { clock } from "./ui.js";
import activity from "./activity.js";
import home from "./home.js";
import today from "./today.js";
import calls from "./calls.js";
import reminders from "./reminders.js";
import medical from "./medical.js";
import records from "./records.js";
import bills from "./bills.js";
import expenses from "./expenses.js";
import orders from "./orders.js";
import people from "./people.js";
import applinks from "./applinks.js";
import users from "./users.js";
import kids from "./kids.js";
import pets from "./pets.js";
import settings from "./settings.js";
import { mountAssist } from "./assist.js";
import { askOnce, checkUrgent } from "./alarm.js";
import { applyTheme, chooseTheme, fillPicker, setThemeDefaults } from "../themes.js";

const TABS = [activity, home, today, calls, reminders, medical, records, bills, expenses, orders, people, applinks, users, kids, pets, settings];
const POLL_MS = 3000;
const IDLE_POLL_MS = 15000;
const ENTER_MS = 1400;
const TAB_ICONS = {
  activity: "💬",
  home: "🏡",
  today: "☀️",
  calls: "📞",
  reminders: "⏰",
  medical: "🩺",
  records: "🧾",
  bills: "🧾",
  expenses: "💰",
  orders: "🛒",
  family: "👪",
  applinks: "🔗",
  users: "🔐",
  kids: "🧒",
  pets: "🐾",
  settings: "⚙️",
};
const TAB_DESC = {
  activity: "Calls, updates and requests from the whole family, newest first",
  today: "Wellbeing status, unhandled alerts, approvals & upcoming calendar",
  calls: "Interactive phone simulator, call history & weekly family call tracker",
  reminders: "Health, bills, kids & family schedules across phone calls and notifications",
  medical: "Health profile, daily medicines, BP/sugar trends & doctor appointments",
  records: "Prescriptions and lab reports read by Sarvam Document AI, with what needs attention",
  bills: "Recurring utility bills, due-date reminders & 1-click payment handoff",
  expenses: "Monthly household & care spending by category",
  orders: "Parent requests & cash-on-delivery orders to local neighbourhood shops",
  family: "Family members, call pause controls, voice postcards & bedtime stories",
  applinks: "Preferred apps and websites for bill payments and doctor bookings",
  users: "Account sign-in, caregiver invites, role permissions & active sessions",
  pets: "Feeding, walks, vet visits and watering, with reminders for whoever looks after them",
};
const PILLARS = [
  { id: "care", key: "groupCare", tabs: [activity, today, calls, reminders, pets] },
  { id: "health", key: "groupHealth", tabs: [medical, records] },
  { id: "money", key: "groupMoney", tabs: [bills, expenses, orders, applinks] },
  { id: "family", key: "family", tabs: [people, kids, users, settings] },
];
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
  return activity;
}

const routeUrl = (tab) => (tab === activity ? "/family" : `/family/${tab.id}`);
const pillarFor = (tab) => PILLARS.find((p) => p.tabs.includes(tab)) ?? null;

const ctx = {
  familyId: Number(localStorage.getItem("familyId")) || null,
  data: null,
  nowIst: null,
  extra: {},
  lang: storedLanguage(LANG_KEY),
  tab: resolveRoute(),
  clockOpen: localStorage.getItem(CLOCK_OPEN_KEY) === "1",
  api,
  toast,
  editing: null,
  confirming: null,
  refresh: () => refresh(true),
  render: () => renderPage(true),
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
};
ctx.t = familyStrings(ctx.lang);
window.__raagCtx = ctx;
wireMenus();
applyTheme("family");
fillPicker($("#theme"), "family", ctx.lang);
$("#theme").addEventListener("change", (ev) => chooseTheme("family", ev.target.value));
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
  el.innerHTML = text;
}

function isBusy() {
  const active = document.activeElement;
  return Boolean(active && $("#page").contains(active) && active.matches("input, select, textarea")) || Boolean($("#page form[data-dirty]"));
}

function tabBadge(t) {
  return ctx.data && t.badge ? t.badge(ctx) : 0;
}

function renderSectionBanner() {
  const bar = $("#subbar");
  const backBtn = $("#back-hub");
  const onSection = Boolean(ctx.tab !== home && ((ctx.familyId && ctx.data) || ctx.tab.allowAnonymous));
  if (backBtn) backBtn.hidden = !onSection;
  if (!onSection) {
    bar.hidden = true;
    return;
  }
  bar.hidden = false;
  const pillar = pillarFor(ctx.tab);
  const siblings = pillar && pillar.tabs.length > 1
    ? html`<div class="sibling-links" aria-label="${ctx.tr("Related sections")}">
        ${join(
          pillar.tabs.map((t) => {
            const b = tabBadge(t);
            return html`<a class="sib-link ${t === ctx.tab ? "current" : ""}" href="${routeUrl(t)}" data-tab="${t.id}"><span aria-hidden="true">${TAB_ICONS[t.id] ?? ""}</span> ${ctx.t[t.id] ?? ctx.tr(t.label)}${b ? html`<span class="count">${b}</span>` : ""}</a>`;
          }),
        )}
      </div>`
    : "";

  paint(
    $("#subnav"),
    html`
      <div class="sec-head-left">
        <a class="crumb-home" href="/family" data-tab="home">← ${ctx.t.home ?? "Home"}</a>
        <div class="sec-title-block">
          <h2><span>${TAB_ICONS[ctx.tab.id] ?? ""}</span> ${ctx.t[ctx.tab.id] ?? ctx.tr(ctx.tab.label)}</h2>
          <p>${ctx.tr(TAB_DESC[ctx.tab.id] ?? "")}</p>
        </div>
      </div>
      ${siblings}`,
  );
}

function welcomeScreen() {
  return html`
    <div class="welcome-hero card">
      <div class="welcome-copy">
        <span class="chip warn">${ctx.tr("Interactive Demo Ready")}</span>
        <h2>${ctx.t.welcome}</h2>
        <p class="muted">${ctx.t.welcomeBody}</p>
        <div class="welcome-actions">
          <button class="btn primary" type="button" data-action="seed-now">✨ ${ctx.t.startDemo}</button>
          <a class="btn" href="/family/users" data-tab="users">🔐 ${ctx.tr("Sign in / Create account")}</a>
          <a class="btn" href="/">← ${ctx.tr("Raag Product Overview")}</a>
        </div>
      </div>
      <div class="welcome-preview">
        <div class="mini-pillar"><strong>📞 ${ctx.tr("Care & Calls")}</strong><small>${ctx.tr("Today · Phone simulator · Reminders")}</small></div>
        <div class="mini-pillar"><strong>🩺 ${ctx.tr("Health")}</strong><small>${ctx.tr("Profile · Medicines · BP trends · Bookings")}</small></div>
        <div class="mini-pillar"><strong>🏠 ${ctx.tr("Home & Money")}</strong><small>${ctx.tr("House bills · Monthly expenses · Local orders")}</small></div>
        <div class="mini-pillar"><strong>👪 ${ctx.tr("Family & Elder")}</strong><small>${ctx.tr("Members · Voice postcards · Bedtime stories")}</small></div>
      </div>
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
  $("#lang").setAttribute("aria-label", ctx.t.language);
  document.querySelectorAll("[data-tr]").forEach((el) => {
    el.textContent = ctx.tr(el.dataset.tr);
  });
  document.querySelectorAll("[data-tr-aria]").forEach((el) => el.setAttribute("aria-label", ctx.tr(el.dataset.trAria)));
  document.querySelectorAll("[data-tr-title]").forEach((el) => el.setAttribute("title", ctx.tr(el.dataset.trTitle)));
  const backBtn = $("#back-hub");
  if (backBtn) backBtn.textContent = `← ${ctx.t.home ?? "Home"}`;
  syncClockDrawer();
}

function renderHeader() {
  const accBtn = $("#account-btn");
  if (accBtn) {
    accBtn.textContent = ctx.authUser ? `👤 ${ctx.authUser.name}` : `🔐 ${ctx.tr("Sign in")}`;
  }
  $("#signout").hidden = !ctx.authUser;
  const d = ctx.data;
  const seedBtn = $("#seed");
  if (!d) {
    if (seedBtn) seedBtn.textContent = ctx.t.startDemo;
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
    $("#elder-home").href = `/link/${elder.link_token}`;
    $("#elder-home").textContent = `👵 ${elder.form_of_address || elder.name} · ${ctx.t.home}`;
    $("#elder-home").hidden = false;
  }
}

let prefsSeen = "";

function syncPrefs() {
  const seen = JSON.stringify(ctx.prefs());
  if (seen === prefsSeen) return;
  prefsSeen = seen;
  setThemeDefaults(ctx.prefs().themes);
  applyTheme("family");
  fillPicker($("#theme"), "family", ctx.lang);
  renderChrome();
}

async function load() {
  const clock = await api("/v1/clock").catch(() => null);
  if (clock) {
    ctx.nowIst = clock.now_ist;
    const formatted = `${dayLabel(istDate(clock.now_ist))}, ${time12(clock.now_ist)}`;
    $("#clock").textContent = formatted;
    $("#clock-pill").textContent = time12(clock.now_ist);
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
  if (!ctx.familyId) {
    if (tab.allowAnonymous && tab.load) ctx.extra[tab.id] = await tab.load(ctx);
    return;
  }
  try {
    const [data, extra] = await Promise.all([
      api(`/v1/families/${ctx.familyId}/dashboard`),
      tab.load ? tab.load(ctx) : null,
    ]);
    ctx.data = data;
    if (tab.load) ctx.extra[tab.id] = extra;
  } catch (err) {
    if (String(err.message).includes("not found")) {
      localStorage.removeItem("familyId");
      ctx.familyId = null;
      ctx.data = null;
    }
  }
}

let chain = Promise.resolve();
let pending = 0;

function refresh(force = false) {
  if (!force && pending) return chain;
  pending += 1;
  chain = chain
    .then(() => load())
    .then(() => {
      renderHeader();
      renderSectionBanner();
      renderPage(force);
      checkUrgent(ctx);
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
  ctx.tab = tab;
  ctx.editing = null;
  ctx.confirming = null;
  if (push) history.pushState(null, "", routeUrl(tab));
  window.scrollTo({ top: 0, behavior: "instant" });
  clearDirty();
  renderSectionBanner();
  renderPage(true, true);
  refresh(true);
}

async function seedDemo(button) {
  return run(async () => {
    const day = istDate(ctx.nowIst);
    await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } });
    const res = await api("/v1/demo/seed", { method: "POST" });
    ctx.familyId = res.id;
    ctx.extra = {};
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" });
  }, `${ctx.t.ready} ${clock("2000-01-01T08:55")}`, button);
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
    return navigateTo(activity);
  }
  const tabEl = ev.target.closest("[data-tab]");
  if (tabEl && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    return navigateTo(TABS.find((t) => t.id === tabEl.dataset.tab));
  }
  const b = ev.target.closest("button, a[data-action]");
  if (!b) return;
  if (b.dataset.action === "seed-now") return seedDemo(b);
  if (b.id === "signout") return users.actions["auth-logout"](ctx, b.dataset, b);
  if (b.dataset.jump) return run(() => jumpTo(b.dataset.jump), null, b);
  if (b.dataset.add) return run(() => moveClock(new Date(new Date(ctx.nowIst).getTime() + Number(b.dataset.add) * 60000)), null, b);
  const action = b.dataset.action && ctx.tab.actions?.[b.dataset.action];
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
  const handler = form && ctx.tab.forms?.[form.dataset.form];
  if (!handler) return;
  ev.preventDefault();
  handler(ctx, new FormData(form), form);
});

function setLanguage(lang) {
  if (!lang || lang === ctx.lang) return;
  ctx.lang = lang;
  $("#lang").value = lang;
  fillPicker($("#theme"), "family", ctx.lang);
  ctx.t = familyStrings(ctx.lang);
  localStorage.setItem(LANG_KEY, ctx.lang);
  renderChrome();
  renderHeader();
  renderSectionBanner();
  renderPage(true);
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
