import { daysAgo, html, istDate, join, rupees, time12 } from "../lib.js";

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
      let word = "All calm";
      if (open.some((a) => a.level === "urgent")) [tone, word] = ["red", "Urgent attention"];
      else if (open.some((a) => a.level === "action") || meds.some((m) => ["missed", "declined"].includes(m.status))) [tone, word] = ["amber", "Needs check-in"];
      if (elder.status !== "active") [tone, word] = ["amber", elder.status === "paused" ? "Calls paused" : "Calls stopped"];
      const doneMeds = meds.filter((m) => m.status === "done").length;
      const nextItem = ctx.data.upcoming.find((u) => u.for_member_id === elder.id && ["scheduled", "pending", "planned"].includes(u.status));
      const summary = [
        meds.length ? `${doneMeds}/${meds.length} medicines confirmed today` : "No medicines due today",
        nextItem ? `Next: ${nextItem.title} at ${time12(nextItem.at_ist)}` : null,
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
            <a class="btn sm" href="/family/today" data-tab="today">Open Today →</a>
            <a class="btn sm" href="${linkHref}">👵 ${name}'s screen →</a>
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
      group: "Care & Calls",
      items: [
        {
          tab: "today",
          icon: "☀️",
          title: ctx.t.today ?? "Today",
          desc: "Daily wellbeing check, unhandled alerts, pending order approvals, and what's due across the week.",
          stat: openAlerts ? `${openAlerts} alert${openAlerts > 1 ? "s" : ""} open` : "All calm · 0 alerts",
          sub: openApprovals ? `${openApprovals} approval waiting` : `${dueToday} items scheduled today`,
          badge: openAlerts + openApprovals,
          urgent: openAlerts > 0,
        },
        {
          tab: "calls",
          icon: "📞",
          title: ctx.t.calls ?? "Calls to parents",
          desc: "Answer live simulated calls in her language, inspect assistant call logs, and track real family conversations.",
          stat: liveCalls ? "📞 Phone ringing now!" : `${d.calls.length} recent call${d.calls.length === 1 ? "" : "s"}`,
          sub: `Last family chat: ${daysAgo(lastTalk)}`,
          badge: liveCalls,
          urgent: liveCalls > 0,
        },
        {
          tab: "reminders",
          icon: "⏰",
          title: ctx.t.reminders ?? "Reminders",
          desc: "Health, bills, kids and family schedules. Parents receive phone calls; adults receive notifications.",
          stat: `${dueToday} today · ${totalUpcoming} upcoming`,
          sub: "Tracks done, later, said no, or missed",
          badge: 0,
        },
      ],
    },
    {
      group: "Health & Medical",
      items: [
        {
          tab: "medical",
          icon: "🩺",
          title: ctx.t.medical ?? "Medical records",
          desc: "Emergency health profile, daily medicine call times, BP & sugar trend charts, and Practo/Apollo booking handoff.",
          stat: latestBp ? `Latest BP: ${latestBp.label}` : `${medItems.length} medicine dose${medItems.length === 1 ? "" : "s"} today`,
          sub: "Blood group, allergies, visits & prescriptions",
          badge: 0,
        },
      ],
    },
    {
      group: "Home & Money",
      items: [
        {
          tab: "bills",
          icon: "🧾",
          title: ctx.t.bills ?? "House bills",
          desc: "Electricity, water, gas, internet and insurance due dates with 1-click Paytm/PhonePe payment handoff.",
          stat: dueSoonBills ? `${dueSoonBills} due soon or overdue` : `${billsList.length} tracked bills`,
          sub: billsData.month_total_paise ? `~${rupees(billsData.month_total_paise)} / month avg` : "Auto-advances due dates when paid",
          badge: overdueBills,
          urgent: overdueBills > 0,
        },
        {
          tab: "expenses",
          icon: "💰",
          title: ctx.t.expenses ?? "Expenses",
          desc: "Monthly spending across categories, combining bill payments and cash expenses Amma mentions on calls.",
          stat: `${rupees(monthSpent)} this month`,
          sub: `${expCount} logged entr${expCount === 1 ? "y" : "ies"}`,
          badge: 0,
        },
        {
          tab: "orders",
          icon: "🛒",
          title: ctx.t.orders ?? "Needs & orders",
          desc: "Requests from Amma turned into cash-on-delivery phone orders to trusted local shops with budget approvals.",
          stat: openNeeds ? `${openNeeds} new request${openNeeds > 1 ? "s" : ""} from parent` : `${activeOrders} active order${activeOrders === 1 ? "" : "s"}`,
          sub: openApprovals ? `${openApprovals} waiting for family approval` : "Address withheld until approved",
          badge: openNeeds + openApprovals,
        },
      ],
    },
    {
      group: "Family & Elder View",
      items: [
        {
          tab: "family",
          icon: "👪",
          title: ctx.t.family ?? "Family",
          desc: "Family members, call pause controls, translated voice postcards from grandchildren, and recorded bedtime stories.",
          stat: `${membersCount} family members`,
          sub: "Send voice postcards & listen to Paati's stories",
          badge: 0,
        },
        {
          tab: "users",
          icon: "🔐",
          title: "Users & access",
          desc: "Manage caregiver accounts, invite family members with roles (Admin, Caregiver, Viewer), and review active sessions.",
          stat: ctx.authUser ? `Signed in as ${ctx.authUser.name}` : "Sign in or claim family",
          sub: "Invites, roles & companion link rotation",
          badge: 0,
        },
        {
          href: elder?.link_token ? `/link/${elder.link_token}` : "/elder",
          icon: "👵",
          title: `${elder ? elder.form_of_address || elder.name : "Elder"} · Companion Screen`,
          desc: "Large-type, zero-clutter Tamil/multilingual screen for your parent to tap a face, speak to dial, or play postcards.",
          stat: "11 Indian languages",
          sub: "Open her dedicated companion screen →",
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
      <p>${item.desc}</p>
    </div>
    <div class="hub-card-meta">
      <strong>${item.stat}</strong>
      <small>${item.sub}</small>
    </div>`;

  if (item.href) {
    return html`<a class="hub-card elder-tile" href="${item.href}">${inner}</a>`;
  }
  return html`<a class="hub-card ${item.urgent ? "attention" : ""}" href="/family/${item.tab}" data-tab="${item.tab}">${inner}</a>`;
}

export default {
  id: "home",
  label: "Home",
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
      <div class="hub">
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
