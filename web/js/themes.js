import { UI_LANGS, pick } from "./languages.js";

export const FAMILY_THEMES = {
  castle: { classes: ["castle-world"], names: ["🏰 Castle", "🏰 கோட்டை", "🏰 क़िला", "🏰 കോട്ട", "🏰 ক্যাসেল", "🏰 કિલ્લો", "🏰 ಕೋಟೆ", "🏰 किल्ला", "🏰 କାସଲ୍", "🏰 ਕੈਸਲ", "🏰 కోట"] },
  night: { classes: ["castle-world", "theme-night"], names: ["🌙 Night castle", "🌙 இரவுக் கோட்டை", "🌙 रात का क़िला", "🌙 രാത്രി കോട്ട", "🌙 রাতের দুর্গ", "🌙 નાઇટ કિલ્લો", "🌙 ರಾತ್ರಿ ಕೋಟೆ", "🌙 रात्रीचा किल्ला", "🌙 ରାତ୍ରି ଦୁର୍ଗ", "🌙 ਰਾਤ ਦਾ ਕਿਲ੍ਹਾ", "🌙 రాత్రి కోట"] },
  notebook: { classes: ["theme-notebook"], names: ["📓 Notebook", "📓 நோட்டுப் புத்தகம்", "📓 नोटबुक", "📓 നോട്ടുബുക്ക്", "📓 নোটবুক", "📓 નોટબુક", "📓 ನೋಟ್ಬುಕ್", "📓 नोंदवही", "📓 ନୋଟବୁକ୍", "📓 ਨੋਟਬੁੱਕ", "📓 నోట్‌బుక్"] },
  chalk: { classes: ["theme-chalk"], names: ["🖍️ Chalkboard", "🖍️ கரும்பலகை", "🖍️ ब्लैकबोर्ड", "🖍️ ബ്ലാക്ക്ബോർഡ്", "🖍️ চকবোর্ড", "🖍️ ચૉકબોર્ડ", "🖍️ ಚಾಕ್‌ಬೋರ್ಡ್", "🖍️ ब्लॅकबोर्ड", "🖍️ ଚକ୍‌ବୋର୍ଡ", "🖍️ ਚਾਕਬੋਰਡ", "🖍️ బల్ల"] },
  ocean: { classes: ["theme-ocean"], names: ["🌊 Ocean", "🌊 கடல்", "🌊 समुद्र", "🌊 കടൽ", "🌊 মহাসাগর", "🌊 સમુદ્ર", "🌊 ಸಾಗರ", "🌊 समुद्र", "🌊 ସମୁଦ୍ର", "🌊 ਸਮੁੰਦਰ", "🌊 సముద్రం"] },
  garden: { classes: ["theme-garden"], names: ["🌿 Garden", "🌿 தோட்டம்", "🌿 बगीचा", "🌿 പൂന്തോട്ടം", "🌿 বাগান", "🌿 બગીચો", "🌿 ತೋಟ", "🌿 बाग", "🌿 ବଗିଚା", "🌿 ਬਾਗ਼", "🌿 తోట"] },
};

export const ELDER_THEMES = {
  calm: { classes: [], names: ["🌿 Calm green", "🌿 பச்சை", "🌿 हरा", "🌿 പച്ച", "🌿 শান্ত সবুজ", "🌿 શાંત લીલો", "🌿 ಶಾಂತ ಹಸಿರು", "🌿 शांत हिरवा", "🌿 ଶାନ୍ତ ସବୁଜ", "🌿 ਸ਼ਾਂਤ ਹਰਾ", "🌿 ప్రశాంతమైన ఆకుపచ్చ"] },
  sunrise: { classes: ["amma-sunrise"], names: ["🌅 Sunrise", "🌅 விடியல்", "🌅 सुबह", "🌅 പുലരി", "🌅 সূর্যোদয়", "🌅 સૂર્યોદય", "🌅 ಸೂರ್ಯೋದಯ", "🌅 सूर्यোদয়", "🌅 ସୂର୍ଯ୍ୟୋଦୟ", "🌅 ਸੂਰਜ ਚੜ੍ਹਨਾ", "🌅 సూర్యోదయం"] },
  lotus: { classes: ["amma-lotus"], names: ["🪷 Lotus", "🪷 தாமரை", "🪷 कमल", "🪷 താമര", "🪷 পদ্ম", "🪷 કમળ", "🪷 ಕಮಲ", "🪷 कमळ", "🪷 ପଦ୍ମ", "🪷 ਕਮਲ", "🪷 తామర"] },
  sky: { classes: ["amma-sky"], names: ["☁️ Sky", "☁️ வானம்", "☁️ आसमान", "☁️ ആകാശം", "☁️ আকাশ", "☁️ આકાશ", "☁️ ಆಕಾಶ", "☁️ आकाश", "☁️ ଆକାଶ", "☁️ ਅਸਮਾਨ", "☁️ ఆకాశం"] },
  chalk: { classes: ["amma-chalk"], names: ["🖍️ Chalkboard", "🖍️ கரும்பலகை", "🖍️ ब्लैकबोर्ड", "🖍️ ബ്ലാക്ക്ബോർഡ്", "🖍️ চকবোর্ড", "🖍️ ચૉકબોર્ડ", "🖍️ ಚಾಕ್‌ಬೋರ್ಡ್", "🖍️ ब्लॅकबोर्ड", "🖍️ ଚକ୍‌ବୋର୍ଡ", "🖍️ ਚਾਕਬੋਰਡ", "🖍️ బల్ల"] },
  contrast: { classes: ["amma-contrast"], names: ["🔆 Easy to read", "🔆 தெளிவாகப் படிக்க", "🔆 साफ़ पढ़ें", "🔆 വ്യക്തമായി വായിക്കാൻ", "🔆 পড়তে সহজ", "🔆 વાંચવામાં સરળ", "🔆 ಓದಲು ಸುಲಭ", "🔆 वाचायला सोपे", "🔆 ପଢିବାକୁ ସହଜ", "🔆 ਪੜ੍ਹਨ ਵਿੱਚ ਆਸਾਨ", "🔆 చదవడానికి సులభం"] },
};

export const KIDS_THEMES = {
  space: { classes: ["kids-world", "kids-theme-space"] },
  sports: { classes: ["kids-world", "kids-theme-sports"] },
  chalk: { classes: ["kids-world", "kids-theme-chalk"] },
  ocean: { classes: ["kids-world", "kids-theme-ocean"] },
};

const KEYS = { family: "raag.theme.family", elder: "raag.theme.elder" };
const SETS = { family: FAMILY_THEMES, elder: ELDER_THEMES };

const uiLang = (lang) => UI_LANGS.find((l) => l.startsWith(String(lang).slice(0, 2)));
export const themeName = (themes, id, lang) => pick(themes[id].names, uiLang(lang));

const familyDefaults = {};

export function setThemeDefaults(themes = {}) {
  Object.assign(familyDefaults, themes);
}

export function currentTheme(scope) {
  const id = localStorage.getItem(KEYS[scope]) ?? familyDefaults[scope];
  return id in SETS[scope] ? id : Object.keys(SETS[scope])[0];
}

const THEME_CLASSES = [...new Set([FAMILY_THEMES, ELDER_THEMES, KIDS_THEMES].flatMap((set) => Object.values(set).flatMap((t) => t.classes)))];

export function wearClasses(classes) {
  document.body.classList.remove(...THEME_CLASSES.filter((c) => !classes.includes(c)));
  document.body.classList.add(...classes);
}

export function applyTheme(scope, id = currentTheme(scope)) {
  wearClasses(SETS[scope][id].classes);
  return id;
}

export function chooseTheme(scope, id) {
  localStorage.setItem(KEYS[scope], id);
  return applyTheme(scope, id);
}

const THEME_WORD = ["Theme", "தீம்", "थीम", "തീം", "থিম", "થીમ", "ಥೀಮ್", "थीम", "ଥିମ୍", "ਥੀਮ", "థీమ్"];

export const themeLabel = (themes, id, lang) => `${pick(THEME_WORD, uiLang(lang))}: ${themeName(themes, id, lang)}`;

export function fillPicker(select, scope, lang) {
  const themes = SETS[scope];
  const id = currentTheme(scope);
  select.innerHTML = Object.keys(themes).map((t) => `<option value="${t}"${t === id ? " selected" : ""}>${themeLabel(themes, t, lang)}</option>`).join("");
}

export function nextTheme(scope) {
  const ids = Object.keys(SETS[scope]);
  return chooseTheme(scope, ids[(ids.indexOf(currentTheme(scope)) + 1) % ids.length]);
}
