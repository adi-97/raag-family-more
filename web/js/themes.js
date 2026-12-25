const LANGS = ["en-IN", "ta-IN", "hi-IN", "ml-IN"];

export const FAMILY_THEMES = {
  castle: { classes: ["castle-world"], names: ["🏰 Castle", "🏰 கோட்டை", "🏰 क़िला", "🏰 കോട്ട"] },
  night: { classes: ["castle-world", "theme-night"], names: ["🌙 Night castle", "🌙 இரவுக் கோட்டை", "🌙 रात का क़िला", "🌙 രാത്രി കോട്ട"] },
  notebook: { classes: ["theme-notebook"], names: ["📓 Notebook", "📓 நோட்டுப் புத்தகம்", "📓 नोटबुक", "📓 നോട്ടുബുക്ക്"] },
  garden: { classes: [], names: ["🌿 Garden", "🌿 தோட்டம்", "🌿 बगीचा", "🌿 പൂന്തോട്ടം"] },
};

export const ELDER_THEMES = {
  calm: { classes: [], names: ["🌿 Calm green", "🌿 பச்சை", "🌿 हरा", "🌿 പച്ച"] },
  sunrise: { classes: ["amma-sunrise"], names: ["🌅 Sunrise", "🌅 விடியல்", "🌅 सुबह", "🌅 പുലരി"] },
  lotus: { classes: ["amma-lotus"], names: ["🪷 Lotus", "🪷 தாமரை", "🪷 कमल", "🪷 താമര"] },
  sky: { classes: ["amma-sky"], names: ["☁️ Sky", "☁️ வானம்", "☁️ आसमान", "☁️ ആകാശം"] },
  contrast: { classes: ["amma-contrast"], names: ["🔆 Easy to read", "🔆 தெளிவாகப் படிக்க", "🔆 साफ़ पढ़ें", "🔆 വ്യക്തമായി വായിക്കാൻ"] },
};

const KEYS = { family: "raag.theme.family", elder: "raag.theme.elder" };
const SETS = { family: FAMILY_THEMES, elder: ELDER_THEMES };

export const themeName = (themes, id, lang) => themes[id].names[Math.max(LANGS.findIndex((l) => l.startsWith(String(lang).slice(0, 2))), 0)];

export function currentTheme(scope) {
  const id = localStorage.getItem(KEYS[scope]);
  return id in SETS[scope] ? id : Object.keys(SETS[scope])[0];
}

export function applyTheme(scope, id = currentTheme(scope)) {
  const themes = SETS[scope];
  const all = new Set(Object.values(themes).flatMap((t) => t.classes));
  all.forEach((c) => document.body.classList.remove(c));
  themes[id].classes.forEach((c) => document.body.classList.add(c));
  localStorage.setItem(KEYS[scope], id);
  return id;
}

export function fillPicker(select, scope, lang) {
  const themes = SETS[scope];
  const id = currentTheme(scope);
  select.innerHTML = Object.keys(themes).map((t) => `<option value="${t}"${t === id ? " selected" : ""}>${themeName(themes, t, lang)}</option>`).join("");
}

export function nextTheme(scope) {
  const ids = Object.keys(SETS[scope]);
  return applyTheme(scope, ids[(ids.indexOf(currentTheme(scope)) + 1) % ids.length]);
}
