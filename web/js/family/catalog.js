import { UI_LANGS } from "../languages.js";

const CATALOG = {};

export const translated = (text, lang) => (lang === UI_LANGS[0] ? text : CATALOG[text]?.[UI_LANGS.indexOf(lang) - 1] ?? text);
