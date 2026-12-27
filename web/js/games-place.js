import { pick } from "./languages.js";

const KIDS_CORNER = ["Kids corner", "குழந்தைகள் பகுதி", "बच्चों का कोना", "കുട്ടികളുടെ കോർണർ", "বাচ্চাদের কর্নার", "બાળકોનો ખૂણો", "ಮಕ್ಕಳ ಮೂಲೆ", "बालकोपरा", "ପିଲାଙ୍କ କୋଣ", "ਬੱਚਿਆਂ ਦਾ ਕੋਨਾ", "పిల్లల కార్నర్"];

export const FROM_KIDS = new URLSearchParams(location.search).get("from") === "kids";
export const GAMES_LANG_KEY = FROM_KIDS ? "familyLang" : "elderLang";
export const kidsBack = (lang) => pick(KIDS_CORNER, lang);
