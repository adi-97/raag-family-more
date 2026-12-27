import { html, istDate, join } from "../lib.js";
import { dualClock, nameOf, titleOf } from "./ui.js";
import { elderMedicines } from "./medicines.js";
import { setupActions, setupCard } from "./setup.js";
import { talkSetupActions, talkSetupCard, talkSetupForms } from "./talk-setup.js";

function elderStatusCard(ctx, elder, liveCalls) {
  const name = nameOf(elder);
  const today = ctx.todayIst();
  const rank = { urgent: 0, action: 1 };
  const open = ctx.data.alerts.filter((a) => a.member_id === elder.id && !a.handled_by).sort((a, b) => (rank[a.level] ?? 2) - (rank[b.level] ?? 2));
  const meds = ctx.data.upcoming.filter((u) => u.for_member_id === elder.id && u.kind === "medicine" && istDate(u.at_ist) === today);
  const doneMeds = meds.filter((m) => m.status === "done").length;
  const nextItem = ctx.data.upcoming.find((u) => u.for_member_id === elder.id && ["scheduled", "pending", "planned"].includes(u.status) && !ctx.isPast(u.at_ist));
  const ringing = liveCalls.some((c) => !c.member_id || c.member_id === elder.id);

  let tone = "green";
  let word = ctx.tr("All calm");
  if (open.some((a) => a.level === "urgent")) [tone, word] = ["red", ctx.tr("Urgent attention")];
  else if (open.some((a) => a.level === "action") || meds.some((m) => ["missed", "declined"].includes(m.status))) [tone, word] = ["amber", ctx.tr("Needs check-in")];
  if (elder.status !== "active") [tone, word] = ["amber", elder.status === "paused" ? ctx.tr("Calls paused") : ctx.tr("Calls stopped")];

  const alertLine = open.length
    ? ctx.count(open.length, "{n} alert open", "{n} alerts open")
    : ctx.tr("No open alerts");
  const alertDetail = open.length ? open[0].text || ctx.tr("Open Today to see what needs you.") : ctx.tr("Everything looks steady.");
  const medsLine = meds.length
    ? ctx.tr("{done}/{total} medicines confirmed today", { done: doneMeds, total: meds.length })
    : ctx.tr("No medicines due today");
  const nextLine = nextItem
    ? ctx.tr("{title} at {time}", { title: titleOf(nextItem), time: dualClock(nextItem.at_ist) })
    : ctx.tr("Nothing else scheduled");
  const linkHref = elder.link_token ? `/link/${elder.link_token}` : "/elder";

  return html`
    <article class="hub-elder-card ${tone}">
      <div class="hub-elder-top">
        <div class="hub-banner-main">
          <span class="dot" aria-hidden="true"></span>
          <div class="hub-banner-title">
            <strong>${name}</strong>
            <span class="chip ${tone === "green" ? "ok" : tone === "red" ? "bad" : "warn"}">${word}</span>
            ${ringing ? html`<span class="chip bad">${ctx.tr("Phone ringing now!")}</span>` : ""}
          </div>
        </div>
        <a class="btn hub-elder-link" href="${linkHref}">👵 ${ctx.tr("{name}'s screen →", { name })}</a>
      </div>
      <div class="hub-elder-facts">
        <div class="hub-fact">
          <span class="hub-fact-label">🚨 ${ctx.tr("Alerts")}</span>
          <strong>${alertLine}</strong>
          <small>${alertDetail}</small>
        </div>
        <div class="hub-fact">
          <span class="hub-fact-label">💊 ${ctx.tr("Medicines today")}</span>
          <strong>${medsLine}</strong>
        </div>
        <div class="hub-fact">
          <span class="hub-fact-label">⏰ ${ctx.tr("Next up")}</span>
          <strong>${nextLine}</strong>
        </div>
      </div>
    </article>`;
}

function elderNowSection(ctx) {
  const elders = ctx.members("elder");
  if (!elders.length) return "";
  const liveCalls = ctx.extra.home?.liveCalls ?? [];
  const heading = elders.length === 1
    ? ctx.tr("How {name} is right now", { name: nameOf(elders[0]) })
    : ctx.tr("How your elders are right now");

  return html`
    <section class="hub-group">
      <header class="hub-group-head">
        <h2><span class="hub-step">1</span> ${heading}</h2>
      </header>
      <div class="grid">
        ${join(elders.map((e) => elderStatusCard(ctx, e, liveCalls)))}
      </div>
    </section>`;
}

function needsYouItems(ctx) {
  const d = ctx.data;
  const ex = ctx.extra.home ?? {};
  const items = [];

  const openAlerts = d.alerts.filter((a) => !a.handled_by && a.level !== "info").sort((a, b) => (a.level === "urgent" ? 0 : 1) - (b.level === "urgent" ? 0 : 1));
  if (openAlerts.length) {
    items.push({
      tab: "today",
      icon: "🚨",
      tone: openAlerts.some((a) => a.level === "urgent") ? "bad" : "warn",
      title: ctx.count(openAlerts.length, "{n} alert needs attention", "{n} alerts need attention"),
      sub: openAlerts[0].text,
      cta: ctx.tr("Review →"),
    });
  }

  const approvals = (d.orders?.orders ?? []).filter((o) => o.approval?.status === "open");
  if (approvals.length) {
    items.push({
      tab: "orders",
      icon: "✅",
      tone: "warn",
      title: ctx.count(approvals.length, "{n} approval waiting", "{n} approvals waiting"),
      sub: approvals.map((o) => o.shop).join(", "),
      cta: ctx.tr("Approve →"),
    });
  }

  const overdueBills = (ex.bills?.bills ?? []).filter((b) => b.status === "overdue" && !b.paid_recently);
  if (overdueBills.length) {
    items.push({
      tab: "bills",
      icon: "🧾",
      tone: "bad",
      title: ctx.count(overdueBills.length, "{n} overdue bill", "{n} overdue bills"),
      sub: overdueBills.map((b) => b.name).join(", "),
      cta: ctx.tr("Pay →"),
    });
  }

  const openNeeds = (d.orders?.needs ?? []).filter((n) => n.status === "open" && !n.claimed_by);
  if (openNeeds.length) {
    items.push({
      tab: "orders",
      icon: "🛒",
      tone: "warn",
      title: ctx.count(openNeeds.length, "{n} new request from parent", "{n} new requests from parent"),
      sub: openNeeds.map((n) => n.text).join(" · "),
      cta: ctx.tr("Handle →"),
    });
  }

  const lowMeds = elderMedicines(ctx, ex.medicines ?? []).filter((m) => m.running_low);
  if (lowMeds.length) {
    items.push({
      tab: "medicines",
      icon: "💊",
      tone: "bad",
      title: ctx.count(lowMeds.length, "{n} medicine is running low", "{n} medicines are running low"),
      sub: lowMeds.map((m) => `${m.name} (${m.tablets_left})`).join(", "),
      cta: ctx.tr("Refill →"),
    });
  }

  return items;
}

function needsYouSection(ctx) {
  const items = needsYouItems(ctx);
  return html`
    <section class="hub-group">
      <header class="hub-group-head">
        <h2><span class="hub-step">2</span> ${ctx.tr("Things that need you")}</h2>
      </header>
      ${items.length
        ? html`<div class="hub-actions-list">
            ${join(
              items.map(
                (it) => html`
                  <a class="hub-action-row ${it.tone}" href="/family/${it.tab}" data-tab="${it.tab}">
                    <span class="hub-action-ico" aria-hidden="true">${it.icon}</span>
                    <span class="hub-action-body">
                      <strong>${it.title}</strong>
                      <small>${it.sub}</small>
                    </span>
                    <span class="hub-action-cta">${it.cta}</span>
                  </a>`,
              ),
            )}
          </div>`
        : html`<div class="card hub-calm-box">
            <span class="hub-calm-ico" aria-hidden="true">✓</span>
            <strong>${ctx.tr("Nothing needs your action right now.")}</strong>
          </div>`}
    </section>`;
}

function pillarCard(ctx, tab) {
  const icon = ctx.tabIcons?.[tab.id] ?? "";
  const title = ctx.t[tab.id] ?? ctx.tr(tab.label);
  const desc = ctx.tr(ctx.tabDesc?.[tab.id] ?? "");
  return html`
    <a class="hub-card" href="/family/${tab.id}" data-tab="${tab.id}">
      <div class="hub-card-top">
        <span class="hub-ico" aria-hidden="true">${icon}</span>
      </div>
      <div class="hub-card-body">
        <h3>${title}</h3>
        <p>${desc}</p>
      </div>
    </a>`;
}

function pillarsSection(ctx) {
  const pillars = ctx.pillars ?? [];
  return html`
    <section class="hub-group">
      <header class="hub-group-head">
        <h2><span class="hub-step">3</span> ${ctx.tr("All sections")}</h2>
      </header>
      <div class="hub-pillars">
        ${join(
          pillars.map(
            (p) => html`
              <div class="hub-pillar-block">
                <h3 class="hub-pillar-title">${ctx.t[p.key] ?? ctx.tr(p.key)}</h3>
                <div class="hub-grid ${p.tabs.length === 2 ? "two" : ""}">
                  ${join(p.tabs.map((t) => pillarCard(ctx, t)))}
                </div>
              </div>`,
          ),
        )}
      </div>
    </section>`;
}

export default {
  id: "home",
  label: "Home",
  actions: { ...setupActions, ...talkSetupActions },
  forms: talkSetupForms,
  async load(ctx) {
    const [liveCalls, bills, medicines] = await Promise.all([
      ctx.demoMode === false ? Promise.resolve([]) : ctx.api(`/v1/sim/calls?family_id=${ctx.familyId}`).catch(() => []),
      ctx.api(`/v1/families/${ctx.familyId}/bills`).catch(() => ({})),
      ctx.api(`/v1/families/${ctx.familyId}/medicines`).catch(() => []),
    ]);
    return { liveCalls, bills, medicines };
  },
  render(ctx) {
    return html`
      <div class="hub castle">
        <div class="castle-gate" aria-hidden="true"><span class="leaf left"></span><span class="leaf right"></span></div>
        <div class="castle-towers" aria-hidden="true"><span class="tower left"></span><span class="tower right"></span></div>
        ${talkSetupCard(ctx)}
        ${setupCard(ctx)}
        ${elderNowSection(ctx)}
        ${needsYouSection(ctx)}
        ${pillarsSection(ctx)}
      </div>`;
  },
};
