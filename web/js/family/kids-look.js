import { html, join, raw } from "../lib.js";
import { KIDS_THEMES } from "../themes.js";

const BURST = 6;
export const BURST_MS = 650;

const HERO_ART = {
  space: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <circle cx="88" cy="28" r="16" fill="#fde047"/>
    <ellipse cx="88" cy="28" rx="26" ry="7" fill="none" stroke="#f97316" stroke-width="3.5" transform="rotate(-18 88 28)"/>
    <circle cx="24" cy="22" r="4" fill="#fef08a"/>
    <circle cx="52" cy="14" r="3" fill="#bae6fd"/>
    <circle cx="102" cy="70" r="3.5" fill="#fef08a"/>
    <path d="M28 74c8-24 26-42 46-48-4 20-20 38-46 48z" fill="#ffffff"/>
    <path d="M56 34c7-5 14-8 18-8 0 4-3 11-8 18z" fill="#fb7185"/>
    <circle cx="51" cy="49" r="7" fill="#38bdf8" stroke="#1e1b4b" stroke-width="2.5"/>
    <path d="M25 75l-10 9 5-14z" fill="#f97316"/>
    <path d="M28 72l-6 6 3-9z" fill="#fde047"/>
  </svg>`,
  sports: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <path d="M22 22h36v18c0 12-8 20-18 20s-18-8-18-20z" fill="#facc15" stroke="#854d0e" stroke-width="2.5"/>
    <path d="M22 26h-8c0 10 4 15 10 16M58 26h8c0 10-4 15-10 16" fill="none" stroke="#facc15" stroke-width="4" stroke-linecap="round"/>
    <rect x="35" y="60" width="10" height="10" fill="#ca8a04"/>
    <rect x="26" y="70" width="28" height="7" rx="3.5" fill="#854d0e"/>
    <circle cx="88" cy="56" r="21" fill="#ffffff" stroke="#0f291e" stroke-width="2.5"/>
    <polygon points="88,45 96,51 93,61 83,61 80,51" fill="#0f291e"/>
    <path d="M88 35v10M96 51l11-3M93 61l7 9M83 61l-7 9M80 51l-11-3" stroke="#0f291e" stroke-width="2"/>
  </svg>`,
  chalk: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <path d="M16 68a38 38 0 0 1 76 0" fill="none" stroke="#f43f5e" stroke-width="6" stroke-linecap="round"/>
    <path d="M24 68a30 30 0 0 1 60 0" fill="none" stroke="#f59e0b" stroke-width="6" stroke-linecap="round"/>
    <path d="M32 68a22 22 0 0 1 44 0" fill="none" stroke="#10b981" stroke-width="6" stroke-linecap="round"/>
    <path d="M40 68a14 14 0 0 1 28 0" fill="none" stroke="#3b82f6" stroke-width="6" stroke-linecap="round"/>
    <polygon points="96,14 100,24 111,25 103,32 105,43 96,37 87,43 89,32 81,25 92,24" fill="#facc15" stroke="#b45309" stroke-width="2"/>
    <circle cx="24" cy="72" r="10" fill="#ffffff"/>
    <circle cx="84" cy="72" r="10" fill="#ffffff"/>
  </svg>`,
  ocean: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <path d="M18 56c0-18 16-30 38-30 18 0 30 10 34 22l16-10-4 18 10 12-18-4c-6 8-19 12-38 12-22 0-38-8-38-20z" fill="#38bdf8" stroke="#0c2d48" stroke-width="2.5"/>
    <path d="M24 60c10 8 28 10 46 6" fill="none" stroke="#e0f2fe" stroke-width="4" stroke-linecap="round"/>
    <circle cx="36" cy="48" r="3.5" fill="#0c2d48"/>
    <path d="M33 56q5 5 11 0" fill="none" stroke="#0c2d48" stroke-width="2.5" stroke-linecap="round"/>
    <path d="M46 22q-4-10-12-10M50 22q4-12 13-10" fill="none" stroke="#bae6fd" stroke-width="3.5" stroke-linecap="round"/>
    <circle cx="96" cy="24" r="5" fill="#fde047"/>
    <circle cx="84" cy="16" r="3.5" fill="#bae6fd"/>
  </svg>`,
};

const LOOKS = {
  space: { icon: "🚀", star: "⭐", streak: "🪐", label: "kidSpace" },
  sports: { icon: "⚽", star: "🏆", streak: "🔥", label: "kidSports" },
  chalk: { icon: "🖍️", star: "🌟", streak: "📚", label: "kidChalk" },
  ocean: { icon: "🐠", star: "🐚", streak: "🌊", label: "kidOcean" },
};
const themeKey = (id) => `raag.kidTheme.${id}`;
let familyTheme = "space";

export function setKidsDefault(theme) {
  familyTheme = theme ?? familyTheme;
}

export const themeOf = (id) => [localStorage.getItem(themeKey(id)), familyTheme].find((t) => LOOKS[t]) ?? "space";
export const kidClasses = (id) => KIDS_THEMES[themeOf(id)].classes;

export function chooseKidTheme(id, theme) {
  if (LOOKS[theme]) localStorage.setItem(themeKey(id), theme);
}

export function themeMenu(ctx, kid) {
  const theme = themeOf(kid.id);
  const now = LOOKS[theme];
  return html`
    <details class="menu kid-look">
      <summary class="kid-look-btn" aria-label="${ctx.tr("Theme")}: ${ctx.t[now.label]}"><span aria-hidden="true">${now.icon}</span> ${ctx.t[now.label]} <span aria-hidden="true">▾</span></summary>
      <div class="menu-panel">
        ${join(Object.entries(LOOKS).map(([name, look]) => html`<button type="button" class="kid-theme ${name === theme ? "on" : ""}" data-action="theme" data-theme="${name}" aria-pressed="${name === theme}"><span aria-hidden="true">${look.icon}</span> ${ctx.t[look.label]}</button>`))}
      </div>
    </details>`;
}

export function hero(ctx, kid, screen, pop) {
  const theme = themeOf(kid.id);
  const look = LOOKS[theme];
  return html`
    <div class="kids-hero">
      <div class="kids-hero-copy">
        <h2 class="kids-greet">${ctx.tr("Hi, {name}!", { name: kid.name })}</h2>
        <div class="kids-stats">
          <span class="stat ${pop ? "pop" : ""}"><span aria-hidden="true">${look.star}</span> <b>${screen.stars_week}</b> <span class="stat-word">${ctx.tr("Stars")}</span></span>
          <span class="stat"><span aria-hidden="true">${look.streak}</span> <b>${screen.streak}</b> <span class="stat-word">${ctx.tr("Streak")}</span></span>
        </div>
      </div>
      <div class="kids-hero-art">${raw(HERO_ART[theme])}</div>
    </div>`;
}

export function burst(el) {
  if (!el) return;
  for (let i = 0; i < BURST; i++) {
    const star = document.createElement("span");
    star.className = "burst";
    star.textContent = "⭐";
    star.style.setProperty("--a", `${(360 / BURST) * i}deg`);
    el.append(star);
    setTimeout(() => star.remove(), BURST_MS);
  }
}
