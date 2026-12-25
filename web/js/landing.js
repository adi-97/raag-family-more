import { $, $$, api, istDate, toast } from "./lib.js";

function syncElderLinks(token) {
  if (!token) return;
  localStorage.setItem("elderToken", token);
  const href = `/link/${token}`;
  ["#nav-elder", "#open-elder", "#door-elder", "#card-elder", "#foot-elder"].forEach((sel) => {
    const el = $(sel);
    if (el) el.href = href;
  });
}

async function hydrateExistingFamily() {
  const savedToken = localStorage.getItem("elderToken");
  if (savedToken) syncElderLinks(savedToken);
  const familyId = Number(localStorage.getItem("familyId"));
  if (!familyId) return;
  try {
    const dash = await api(`/v1/families/${familyId}/dashboard`);
    const elder = dash.members?.find((m) => m.role === "elder");
    if (elder?.link_token) syncElderLinks(elder.link_token);
    const names = (dash.members ?? []).map((m) => m.form_of_address || m.name).join(", ");
    const pill = $("#live-family");
    if (pill && names) {
      pill.textContent = `✓ Active family loaded: ${names}`;
      pill.hidden = false;
    }
    const btn = $("#launch-demo");
    if (btn) btn.textContent = "🏡 Continue to Family Hub →";
  } catch (_) {
    localStorage.removeItem("familyId");
  }
}

async function seedAndEnter(button) {
  if (Number(localStorage.getItem("familyId")) && button.id === "launch-demo") {
    location.href = "/family";
    return;
  }
  button.classList.add("busy");
  try {
    const clock = await api("/v1/clock").catch(() => null);
    const day = istDate(clock?.now_ist ?? new Date().toISOString());
    await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } }).catch(() => null);
    const res = await api("/v1/demo/seed", { method: "POST" });
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" }).catch(() => null);
    const dash = await api(`/v1/families/${res.id}/dashboard`).catch(() => null);
    const elder = dash?.members?.find((m) => m.role === "elder");
    if (elder?.link_token) localStorage.setItem("elderToken", elder.link_token);
    location.href = "/family";
  } catch (err) {
    toast(err.message);
    button.classList.remove("busy");
  }
}

$("#launch-demo")?.addEventListener("click", (ev) => seedAndEnter(ev.currentTarget));
$("#walk-seed")?.addEventListener("click", (ev) => seedAndEnter(ev.currentTarget));

document.addEventListener("click", (ev) => {
  const pill = ev.target.closest("[data-filter]");
  if (!pill) return;
  const group = pill.dataset.filter;
  $$("[data-filter]").forEach((p) => p.setAttribute("aria-selected", String(p === pill)));
  $$("#atlas-grid .sec-card").forEach((card) => {
    card.hidden = group !== "all" && card.dataset.group !== group;
  });
});

hydrateExistingFamily();
