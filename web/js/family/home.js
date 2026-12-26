import { html, istDate, join, rupees } from "../lib.js";
import { agoText, clock } from "./ui.js";
import { setupActions, setupCard } from "./setup.js";
import { talkSetupActions, talkSetupCard, talkSetupForms } from "./talk-setup.js";

function elderBanner(ctx) {
  const elders = ctx.members("elder");
  if (!elders.length) return "";
  const today = ctx.todayIst();
  return join(
    elders.map((elder) => {
      const name = elder.form_of_address || elder.name;
      const open = ctx.data.alerts.filter((a) => a.member_id === elder.id && !a.handled_by);
      const meds = ctx.data.upcoming.filter((u) => u.for_member_id === elder.id && u.kind === "medicine" && istDate(u.at_ist) === today);
      let tone = "green";
      let word = ctx.tr("All calm");
      if (open.some((a) => a.level === "urgent")) [tone, word] = ["red", ctx.tr("Urgent attention")];
      else if (open.some((a) => a.level === "action") || meds.some((m) => ["missed", "declined"].includes(m.status))) [tone, word] = ["amber", ctx.tr("Needs check-in")];
      if (elder.status !== "active") [tone, word] = ["amber", elder.status === "paused" ? ctx.tr("Calls paused") : ctx.tr("Calls stopped")];
      const doneMeds = meds.filter((m) => m.status === "done").length;
      const nextItem = ctx.data.upcoming.find((u) => u.for_member_id === elder.id && ["scheduled", "pending", "planned"].includes(u.status));
      const summary = [
        meds.length ? ctx.tr("{done}/{total} medicines confirmed today", { done: doneMeds, total: meds.length }) : ctx.tr("No medicines due today"),
        nextItem ? ctx.tr("Next: {title} at {time}", { title: nextItem.title, time: clock(nextItem.at_ist) }) : null,
      ].filter(Boolean).join(" · ");
      const linkHref = elder.link_token ? `/link/${elder.link_token}` : "/elder";
      return html`
        <div class="hub-banner ${tone}">
          <div class="hub-banner-main">
            <span class="dot" aria-hidden="true"></span>
            <div>
              <div class="hub-banner-title"><strong>${name}</strong> <span class="chip ${tone === "green" ? "ok" : tone === "red" ? "bad" : "warn"}">${word}</span></div>
              <p>${summary}</p>
            </div>
          </div>
          <div class="hub-banner-actions">
            <a class="btn sm" href="/family/today" data-tab="today">${ctx.tr("Open Today →")}</a>
            <a class="btn sm" href="${linkHref}">👵 ${ctx.tr("{name}'s screen →", { name })}</a>
          </div>
        </div>`;
    }),
  );
}

function sectionStats(ctx) {
  const d = ctx.data;
  const ex = ctx.extra.home ?? {};
  const today = ctx.todayIst();
  const openAlerts = d.alerts.filter((a) => !a.handled_by && a.level !== "info").length;
  const openApprovals = (d.orders?.orders ?? []).filter((o) => o.approval?.status === "open").length;
  const liveCalls = (ex.liveCalls ?? []).length;
  const closeRows = Array.isArray(d.closeness) ? d.closeness : d.closeness?.elders ?? [];
  const lastTalk = closeRows[0]?.last_real_conversation_days;

  const dueToday = d.upcoming.filter((u) => istDate(u.at_ist) === today).length;
  const totalUpcoming = d.upcoming.length;

  const care0 = (d.care ?? [])[0];
  const latestBp = care0?.readings?.find((r) => r.kind === "bp");
  const medItems = d.upcoming.filter((u) => u.kind === "medicine" && istDate(u.at_ist) === today);

  const billsData = ex.bills ?? {};
  const billsList = billsData.bills ?? [];
  const overdueBills = billsList.filter((b) => b.status === "overdue" && !b.paid_recently).length;
  const dueSoonBills = billsData.due_soon_count ?? 0;

  const expData = ex.expenses ?? {};
  const monthSpent = expData.total_paise ?? 0;
  const expCount = (expData.expenses ?? expData.items ?? []).length;

  const openNeeds = (d.orders?.needs ?? []).filter((n) => n.status === "open" && !n.claimed_by).length;
  const activeOrders = (d.orders?.orders ?? []).filter((o) => !["delivered", "declined", "failed"].includes(o.state)).length;

  const membersCount = d.members.length;
  const elder = d.members.find((m) => m.role === "elder");

  return [
    {
      group: ctx.tr("Care & Calls"),
      items: [
        {
          tab: "today",
          icon: "☀️",
          title: ctx.t.today,
          stat: openAlerts ? ctx.count(openAlerts, "{n} alert open", "{n} alerts open") : ctx.tr("All calm · 0 alerts"),
          sub: openApprovals ? ctx.count(openApprovals, "{n} approval waiting", "{n} approvals waiting") : ctx.count(dueToday, "{n} item scheduled today", "{n} items scheduled today"),
          badge: openAlerts + openApprovals,
          urgent: openAlerts > 0,
        },
        {
          tab: "calls",
          icon: "📞",
          title: ctx.t.calls ?? "Calls to parents",
          stat: liveCalls ? ctx.tr("Phone ringing now!") : ctx.count(d.calls.length, "{n} recent call", "{n} recent calls"),
          sub: ctx.tr("Last family chat: {when}", { when: agoText(lastTalk) }),
          badge: liveCalls,
          urgent: liveCalls > 0,
        },
        {
          tab: "reminders",
          icon: "⏰",
          title: ctx.t.reminders ?? "Reminders",
          stat: ctx.tr("{today} today · {upcoming} upcoming", { today: dueToday, upcoming: totalUpcoming }),
          sub: ctx.tr("Tracks done, later, said no, or missed"),
          badge: 0,
        },
      ],
    },
    {
      group: ctx.tr("Health & Medical"),
      items: [
        {
          tab: "medical",
          icon: "🩺",
          title: ctx.t.medical ?? "Medical records",
          stat: latestBp ? ctx.tr("Latest BP: {bp}", { bp: latestBp.label }) : ctx.count(medItems.length, "{n} medicine dose today", "{n} medicine doses today"),
          sub: ctx.tr("Blood group, allergies, visits & prescriptions"),
          badge: 0,
        },
      ],
    },
    {
      group: ctx.tr("Home & Money"),
      items: [
        {
          tab: "bills",
          icon: "🧾",
          title: ctx.t.bills ?? "House bills",
          stat: dueSoonBills ? ctx.tr("{n} due soon or overdue", { n: dueSoonBills }) : ctx.count(billsList.length, "{n} tracked bill", "{n} tracked bills"),
          sub: billsData.month_total_paise ? ctx.tr("~{amount} / month avg", { amount: rupees(billsData.month_total_paise) }) : ctx.tr("Auto-advances due dates when paid"),
          badge: overdueBills,
          urgent: overdueBills > 0,
        },
        {
          tab: "expenses",
          icon: "💰",
          title: ctx.t.expenses ?? "Expenses",
          stat: ctx.tr("{amount} this month", { amount: rupees(monthSpent) }),
          sub: ctx.count(expCount, "{n} logged entry", "{n} logged entries"),
          badge: 0,
        },
        {
          tab: "orders",
          icon: "🛒",
          title: ctx.t.orders ?? "Needs & orders",
          stat: openNeeds ? ctx.count(openNeeds, "{n} new request from parent", "{n} new requests from parent") : ctx.count(activeOrders, "{n} active order", "{n} active orders"),
          sub: openApprovals ? ctx.tr("{n} waiting for family approval", { n: openApprovals }) : ctx.tr("Address withheld until approved"),
          badge: openNeeds + openApprovals,
        },
      ],
    },
    {
      group: ctx.tr("Family & Elder View"),
      items: [
        {
          tab: "family",
          icon: "👪",
          title: ctx.t.family ?? "Family",
          stat: ctx.count(membersCount, "{n} family member", "{n} family members"),
          sub: ctx.tr("Send voice postcards & listen to {elder}'s stories"),
          badge: 0,
        },
        {
          tab: "users",
          icon: "🔐",
          title: ctx.tr("Users & access"),
          stat: ctx.authUser ? ctx.tr("Signed in as {name}", { name: ctx.authUser.name }) : ctx.tr("Sign in or claim family"),
          sub: ctx.tr("Invites, roles & companion link rotation"),
          badge: 0,
        },
        {
          href: elder?.link_token ? `/link/${elder.link_token}` : "/elder",
          icon: "👵",
          title: ctx.tr("{name} · Companion Screen", { name: elder ? elder.form_of_address || elder.name : ctx.tr("Elder") }),
          stat: ctx.tr("11 Indian languages"),
          sub: ctx.tr("Open her dedicated companion screen →"),
        },
      ],
    },
  ];
}

function renderCard(item) {
  const badge = item.badge ? html`<span class="hub-badge ${item.urgent ? "bad" : ""}">${item.badge}</span>` : "";
  const inner = html`
    <div class="hub-card-top">
      <span class="hub-ico" aria-hidden="true">${item.icon}</span>
      ${badge}
    </div>
    <div class="hub-card-body">
      <h3>${item.title}</h3>
    </div>
    <div class="hub-card-meta">
      <strong>${item.stat}</strong>
      <small>${item.sub}</small>
    </div>`;

  if (item.href) {
    return html`<a class="hub-card door elder-tile" href="${item.href}">${inner}</a>`;
  }
  return html`<a class="hub-card door ${item.urgent ? "attention" : ""}" href="/family/${item.tab}" data-tab="${item.tab}">${inner}</a>`;
}

export default {
  id: "home",
  label: "Home",
  actions: { ...setupActions, ...talkSetupActions },
  forms: talkSetupForms,
  async load(ctx) {
    const month = ctx.todayIst().slice(0, 7);
    const [liveCalls, bills, expenses] = await Promise.all([
      ctx.api(`/v1/sim/calls?family_id=${ctx.familyId}`).catch(() => []),
      ctx.api(`/v1/families/${ctx.familyId}/bills`).catch(() => ({})),
      ctx.api(`/v1/families/${ctx.familyId}/expenses?month=${month}`).catch(() => ({})),
    ]);
    return { liveCalls, bills, expenses };
  },
  render(ctx) {
    const groups = sectionStats(ctx);
    return html`
      <div class="hub castle">
        <div class="castle-gate" aria-hidden="true"><span class="leaf left"></span><span class="leaf right"></span></div>
        <div class="castle-towers" aria-hidden="true"><span class="tower left"></span><span class="tower right"></span></div>
        ${talkSetupCard(ctx)}
        ${setupCard(ctx)}
        ${elderBanner(ctx)}
        ${join(
          groups.map(
            (g) => html`
              <section class="hub-group">
                <header class="hub-group-head">
                  <h2>${g.group}</h2>
                </header>
                <div class="hub-grid ${g.items.length === 1 ? "single" : g.items.length === 2 ? "two" : ""}">
                  ${join(g.items.map(renderCard))}
                </div>
              </section>`,
          ),
        )}
      </div>`;
  },
};
