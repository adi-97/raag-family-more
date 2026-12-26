const LANGUAGES = [
  { code: "ta-IN", name: "Tamil", native: "தமிழ்" },
  { code: "en-IN", name: "English", native: "English" },
  { code: "hi-IN", name: "Hindi", native: "हिन्दी" },
  { code: "bn-IN", name: "Bengali", native: "বাংলা" },
  { code: "gu-IN", name: "Gujarati", native: "ગુજરાતી" },
  { code: "kn-IN", name: "Kannada", native: "ಕನ್ನಡ" },
  { code: "ml-IN", name: "Malayalam", native: "മലയാളം" },
  { code: "mr-IN", name: "Marathi", native: "मराठी" },
  { code: "od-IN", name: "Odia", native: "ଓଡ଼ିଆ" },
  { code: "pa-IN", name: "Punjabi", native: "ਪੰਜਾਬੀ" },
  { code: "te-IN", name: "Telugu", native: "తెలుగు" },
];

export const DEFAULT_LANGUAGE = "ta-IN";

const BY_CODE = Object.fromEntries(LANGUAGES.map((l) => [l.code, l]));

const BRAND = { "ta-IN": "ராகம்", "ml-IN": "രാഗം", "te-IN": "రాగం", "kn-IN": "ರಾಗ" };
export const brandName = (code) => BRAND[code] ?? "Raag";

export const languageName = (code) => BY_CODE[code]?.name ?? code;
const isLanguage = (code) => code in BY_CODE;

export const speechCode = (code) => (code === "od-IN" ? "or-IN" : code);

export function storedLanguage(key, fallback = DEFAULT_LANGUAGE) {
  const saved = localStorage.getItem(key);
  return isLanguage(saved) ? saved : isLanguage(fallback) ? fallback : DEFAULT_LANGUAGE;
}

export function pickerOptions(selected) {
  return LANGUAGES.map((l) => `<option value="${l.code}"${l.code === selected ? " selected" : ""}>${l.native}${l.native === l.name ? "" : ` · ${l.name}`}</option>`).join("");
}

export const UI_LANGS = ["en-IN", "ta-IN", "hi-IN", "ml-IN", "bn-IN", "gu-IN", "kn-IN", "mr-IN", "od-IN", "pa-IN", "te-IN"];
export const pick = (row, lang) => row[UI_LANGS.indexOf(lang)] ?? row[0];
const PARENT = ["your parent", "உங்கள் பெற்றோர்", "अपने माता-पिता", "നിങ്ങളുടെ മാതാപിതാക്കളെ", "আপনার বাবা-মা", "તમારાં માતા-પિતા", "ನಿಮ್ಮ ಪೋಷಕರು", "तुमचे आई-वडील", "ଆପଣଙ୍କ ବାପାମା", "ਆਪਣੇ ਮਾਪਿਆਂ", "మీ తల్లిదండ్రులు"];
export const parentWord = (lang) => pick(PARENT, lang);

const DATE_NAMES = {
  "pa-IN": {
    months: ["ਜਨਵਰੀ", "ਫ਼ਰਵਰੀ", "ਮਾਰਚ", "ਅਪ੍ਰੈਲ", "ਮਈ", "ਜੂਨ", "ਜੁਲਾਈ", "ਅਗਸਤ", "ਸਤੰਬਰ", "ਅਕਤੂਬਰ", "ਨਵੰਬਰ", "ਦਸੰਬਰ"],
    days: ["ਐਤਵਾਰ", "ਸੋਮਵਾਰ", "ਮੰਗਲਵਾਰ", "ਬੁੱਧਵਾਰ", "ਵੀਰਵਾਰ", "ਸ਼ੁੱਕਰਵਾਰ", "ਸ਼ਨਿੱਚਰਵਾਰ"],
    short: ["ਐਤ", "ਸੋਮ", "ਮੰਗਲ", "ਬੁੱਧ", "ਵੀਰ", "ਸ਼ੁੱਕਰ", "ਸ਼ਨਿੱਚਰ"],
  },
  "od-IN": {
    months: ["ଜାନୁଆରୀ", "ଫେବୃଆରୀ", "ମାର୍ଚ୍ଚ", "ଅପ୍ରେଲ", "ମଇ", "ଜୁନ", "ଜୁଲାଇ", "ଅଗଷ୍ଟ", "ସେପ୍ଟେମ୍ବର", "ଅକ୍ଟୋବର", "ନଭେମ୍ବର", "ଡିସେମ୍ବର"],
    days: ["ରବିବାର", "ସୋମବାର", "ମଙ୍ଗଳବାର", "ବୁଧବାର", "ଗୁରୁବାର", "ଶୁକ୍ରବାର", "ଶନିବାର"],
    short: ["ରବି", "ସୋମ", "ମଙ୍ଗଳ", "ବୁଧ", "ଗୁରୁ", "ଶୁକ୍ର", "ଶନି"],
  },
};
const WEEK = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export function dateText(date, lang, long = false, timeZone = "Asia/Kolkata") {
  const names = DATE_NAMES[lang];
  const size = long ? "long" : "short";
  if (!names) return date.toLocaleDateString(speechCode(lang), { weekday: size, day: "numeric", month: size, timeZone });
  const part = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone, weekday: "short", day: "numeric", month: "numeric" }).formatToParts(date).map((p) => [p.type, p.value]));
  return `${(long ? names.days : names.short)[WEEK.indexOf(part.weekday)]}, ${part.day} ${names.months[part.month - 1]}`;
}

export const weekdayText = (day, lang) => DATE_NAMES[lang]?.short[day] ?? new Date(Date.UTC(2000, 0, 2 + day)).toLocaleDateString(speechCode(lang), { weekday: "short", timeZone: "UTC" });
export const monthText = (month, lang) => DATE_NAMES[lang]?.months[month] ?? new Date(Date.UTC(2000, month, 1)).toLocaleDateString(speechCode(lang), { month: "short", timeZone: "UTC" });
