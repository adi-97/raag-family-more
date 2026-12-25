import { $, AUTH_TOKEN_KEY, api, html, istDate, join, toast } from "./lib.js";
import { helpButton, tour } from "./tour.js";
import { HOME_TOUR } from "./tours.js";
import { applyTheme, fillPicker } from "./themes.js";

const FEATURES = [
  { icon: "✨", label: "Overview", href: "/family" },
  { icon: "📅", label: "Today", href: "/family/today" },
  { icon: "📞", label: "Calls", href: "/family/calls" },
  { icon: "⏰", label: "Reminders", href: "/family/reminders" },
  { icon: "🩺", label: "Medical", href: "/family/medical" },
  { icon: "🧾", label: "Bills", href: "/family/bills" },
  { icon: "💰", label: "Expenses", href: "/family/expenses" },
  { icon: "🛒", label: "Orders", href: "/family/orders" },
  { icon: "👪", label: "Family", href: "/family/family" },
  { icon: "🔐", label: "Users & access", href: "/family/users" },
  { icon: "🔗", label: "Apps", href: "/family/applinks" },
  { icon: "🎙️", label: "Voice messages", href: "/family/family" },
];

const tile = (t) => html`<a class="tile" href="${t.href}"><span class="stamp" aria-hidden="true">${t.icon}</span><span class="tile-label">${t.label}</span></a>`;

function paint(elderHref) {
  $("#features").innerHTML = join(FEATURES.map(tile)).__html;
  $("#elder-link").href = elderHref;
}

async function current() {
  const familyId = Number(localStorage.getItem("familyId"));
  if (!familyId) return null;
  try {
    return await api(`/v1/families/${familyId}/dashboard`);
  } catch (_) {
    localStorage.removeItem("familyId");
    return null;
  }
}

async function startDemo(button) {
  button.classList.add("busy");
  try {
    const clock = await api("/v1/clock").catch(() => null);
    const day = istDate(clock?.now_ist ?? new Date().toISOString());
    await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } }).catch(() => null);
    const res = await api("/v1/demo/seed", { method: "POST" });
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" }).catch(() => null);
    await boot();
  } catch (err) {
    toast(err.message);
  } finally {
    button.classList.remove("busy");
  }
}

const ROLE_KEY = "raagRole";
const elderHref = () => {
  const token = localStorage.getItem("elderToken");
  return token ? `/link/${token}` : "/elder";
};
const freshLaunch = () => !document.referrer || new URL(document.referrer).origin !== location.origin;

function showGate(open) {
  $("#role-gate").hidden = !open;
  document.body.classList.toggle("gated", open);
}

function chooseRole(role) {
  localStorage.setItem(ROLE_KEY, role);
  if (role === "user") return location.assign(elderHref());
  showGate(false);
  tour("home", HOME_TOUR, { lang: "en-IN" });
}

async function showAccount() {
  const user = localStorage.getItem(AUTH_TOKEN_KEY) ? (await api("/v1/auth/me").catch(() => null))?.user : null;
  if (!user) localStorage.removeItem(AUTH_TOKEN_KEY);
  $("#account").textContent = user ? `👤 ${user.name}` : "🔐 Sign in";
  $("#signout").hidden = !user;
}

async function signOut() {
  await api("/v1/auth/logout", { method: "POST" }).catch(() => null);
  localStorage.removeItem(AUTH_TOKEN_KEY);
  toast("Signed out.");
  showAccount();
}

async function boot() {
  const dash = await current();
  const elder = dash?.members?.find((m) => m.role === "elder" && m.link_token);
  if (elder) localStorage.setItem("elderToken", elder.link_token);
  const token = elder?.link_token ?? localStorage.getItem("elderToken");
  paint(token ? `/link/${token}` : "/elder");
  const pill = $("#family-pill");
  pill.hidden = !dash;
  if (dash) pill.textContent = dash.members.filter((m) => m.role !== "child").map((m) => m.form_of_address || m.name).join(" · ");
  $("#start-demo").textContent = dash ? "Reset demo family" : "Start demo family";
}

$("#start-demo").addEventListener("click", (ev) => startDemo(ev.currentTarget));
$("#signout").addEventListener("click", signOut);
applyTheme("family");
fillPicker($("#theme"), "family", "en-IN");
$("#theme").addEventListener("change", (ev) => applyTheme("family", ev.target.value));
showAccount();
$("#switch-role").addEventListener("click", () => showGate(true));
$("#role-gate").addEventListener("click", (ev) => {
  const choice = ev.target.closest("[data-role]");
  if (choice) chooseRole(choice.dataset.role);
});

const role = localStorage.getItem(ROLE_KEY);
if (role === "user" && freshLaunch()) location.replace(elderHref());
else {
  showGate(!role);
  $("#elder-link").before(helpButton("en-IN", () => tour("home", HOME_TOUR, { lang: "en-IN", force: true })));
  boot().then(() => role && tour("home", HOME_TOUR, { lang: "en-IN" }));
}
