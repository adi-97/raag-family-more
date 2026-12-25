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

const DEFAULT_LANGUAGE = "ta-IN";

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
