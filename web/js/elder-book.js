import { ELDER_THEMES, applyTheme, currentTheme, nextTheme, themeName } from "./themes.js";

const PAGES = [
  { id: "assistant-card", icon: "💬", label: { ta: "பேசு", en: "Talk", hi: "बात", ml: "സംസാരം" } },
  { id: "contacts-card", icon: "📞", label: { ta: "குடும்பம்", en: "Family", hi: "परिवार", ml: "കുടുംബം" } },
  { id: "messages", icon: "💌", label: { ta: "செய்திகள்", en: "Messages", hi: "संदेश", ml: "സന്ദേശം" } },
  { id: "favourites", icon: "🎵", label: { ta: "பிடித்தவை", en: "Favourites", hi: "पसंद", ml: "ഇഷ്ടം" } },
  { id: "voice-notes", icon: "🎙️", label: { ta: "குரல்", en: "Voice", hi: "आवाज़", ml: "ശബ്ദം" } },
];
const TURN_MS = 320;
const SWIPE_PX = 60;

const app = document.querySelector(".elder-app");
const nav = document.createElement("nav");
nav.className = "book-tabs";
nav.setAttribute("aria-label", "Raag");
let current = PAGES[0].id;
let lastIndex = 0;

const lang = () => document.documentElement.lang || "ta";
const sectionOf = (id) => document.getElementById(id);
const available = () => PAGES.filter((p) => {
  const el = sectionOf(p.id);
  return el && !el.hidden;
});

function paintTabs() {
  const pages = available();
  if (!pages.some((p) => p.id === current)) current = pages[0]?.id ?? current;
  nav.innerHTML = pages
    .map((p) => `<button type="button" class="book-tab${p.id === current ? " on" : ""}" data-page="${p.id}" aria-pressed="${p.id === current}"><span aria-hidden="true">${p.icon}</span><span>${p.label[lang()] ?? p.label.en}</span></button>`)
    .join("");
}

function show(id) {
  const pages = available();
  const index = pages.findIndex((p) => p.id === id);
  if (index < 0) return;
  const forward = index >= lastIndex;
  lastIndex = index;
  current = id;
  for (const p of PAGES) {
    const el = sectionOf(p.id);
    if (!el) continue;
    el.classList.add("book-page");
    const on = p.id === id;
    el.classList.toggle("page-on", on);
    if (on) {
      el.classList.remove("turn-next", "turn-back");
      void el.offsetWidth;
      el.classList.add(forward ? "turn-next" : "turn-back");
      setTimeout(() => el.classList.remove("turn-next", "turn-back"), TURN_MS);
    }
  }
  paintTabs();
  if (nav.getBoundingClientRect().top < 0) nav.scrollIntoView({ block: "start", behavior: "smooth" });
}

function step(delta) {
  const pages = available();
  const index = pages.findIndex((p) => p.id === current);
  const next = pages[index + delta];
  if (next) show(next.id);
}

nav.addEventListener("click", (event) => {
  const tab = event.target.closest(".book-tab");
  if (tab) show(tab.dataset.page);
});

let touchX = null;
app.addEventListener("touchstart", (event) => {
  touchX = event.target.closest("input, select, .composer") ? null : event.touches[0].clientX;
}, { passive: true });
app.addEventListener("touchend", (event) => {
  if (touchX === null) return;
  const dx = event.changedTouches[0].clientX - touchX;
  touchX = null;
  if (Math.abs(dx) > SWIPE_PX) step(dx < 0 ? 1 : -1);
});

const watched = new WeakSet();
const watcher = new MutationObserver(() => refresh());

function refresh() {
  for (const p of PAGES) {
    const el = sectionOf(p.id);
    if (!el) continue;
    el.classList.add("book-page");
    if (!watched.has(el)) {
      watched.add(el);
      watcher.observe(el, { attributes: true, attributeFilter: ["hidden"] });
    }
  }
  const el = sectionOf(current);
  if (el && !el.hidden) {
    for (const p of PAGES) sectionOf(p.id)?.classList.toggle("page-on", p.id === current);
  } else {
    const first = available()[0];
    if (first) show(first.id);
  }
  paintTabs();
}

document.querySelector(".elder-greeting")?.after(nav);
app.classList.add("book");
new MutationObserver(() => refresh()).observe(app, { childList: true });
const themeButton = document.getElementById("theme-btn");
const paintTheme = () => {
  themeButton.textContent = themeName(ELDER_THEMES, currentTheme("elder"), lang());
};
themeButton.addEventListener("click", () => {
  nextTheme("elder");
  paintTheme();
});
applyTheme("elder");
paintTheme();
new MutationObserver(() => {
  paintTabs();
  paintTheme();
}).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
document.addEventListener("raag:open-page", (event) => show(event.detail));
refresh();
