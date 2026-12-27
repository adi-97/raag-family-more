import { html, join } from "../lib.js";

const TASKS = [
  ["💊", "Add a medicine or change its times", "Open Health, then Medicines. Use Add a medicine, or Edit on any row.", "medicines"],
  ["📄", "Upload a prescription or lab report", "Open Health, then Papers. Upload a photo or PDF, then add its medicines in one tap.", "records"],
  ["🩺", "Note blood pressure, sugar or a doctor visit", "Open Health, then Readings.", "medical"],
  ["📞", "See her calls and what was said", "Open Calls. Each call has a short summary.", "calls"],
  ["⏰", "Set a daily call or reminder for her", "Open Calls, then Reminders, and pick a time.", "reminders"],
  ["💬", "See what the family shared", "Open Calls, then Family activity.", "activity"],
  ["🧾", "Keep track of a house bill", "Open Money, then Bills, and add it with its due date.", "bills"],
  ["💰", "Note what was spent", "Open Money, then Expenses.", "expenses"],
  ["🛒", "Order something from a local shop", "Open Money, then Orders.", "orders"],
  ["👪", "Add a family member or set where they live", "Open Family, then People. Edit a member to set their time zone.", "family"],
  ["📬", "Read and answer messages from {elder}", "Open Family, then Messages. Her messages are at the top; press Reply to answer.", "messages"],
  ["📖", "Hear the stories {elder} told", "Open Family, then Stories.", "stories"],
  ["🔐", "Invite a caregiver or choose who sees what", "Open ☰, then Users & access.", "users"],
  ["🔔", "Get urgent alerts on your phone", "Open ☰, then Customize, and turn on phone alerts.", "settings"],
];

export default {
  id: "guide",
  label: "Guide",
  allowAnonymous: true,
  render(ctx) {
    return html`
      <section class="card guide">
        <p class="muted">${ctx.tr("Raag has five sections at the bottom: Home, Health, Calls, Money and Family. ☰ holds this guide, users and settings.")}</p>
        <ul class="guide-list">
          ${join(
            TASKS.map(
              ([icon, q, a, tab]) => html`
                <li class="guide-item">
                  <span class="guide-ico" aria-hidden="true">${icon}</span>
                  <div class="guide-text">
                    <strong>${ctx.tr(q)}</strong>
                    <small class="muted">${ctx.tr(a)}</small>
                  </div>
                  <a class="btn sm" href="/family/${tab}" data-tab="${tab}">${ctx.tr("Go there")} →</a>
                </li>`,
            ),
          )}
        </ul>
      </section>`;
  },
};
