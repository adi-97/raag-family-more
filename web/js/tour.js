import { named } from "./lib.js";
import { parentWord, pick, storedLanguage } from "./languages.js";

const DONE = ["Done", "முடிந்தது", "हो गया", "കഴിഞ്ഞു", "সম্পন্ন", "પૂર્ણ થયું", "ಆಗಿದೆ", "झाले", "ସରିଲା", "ਹੋ ਗਿਆ", "పూర్తయింది"];
const NEXT = ["Next", "அடுத்து", "आगे", "അടുത്തത്", "পরবর্তী", "આગળ", "ಮುಂದೆ", "पुढे", "ପରବର୍ତ୍ତୀ", "ਅੱਗੇ", "తరువాత"];
const BACK = ["Back", "பின்", "पीछे", "പിന്നോട്ട്", "ফিরে যান", "પાછા", "ಹಿಂತಿರುಗಿ", "मागे", "ଫେରିବା", "ਵਾਪਸ", "వెనక్కి"];
const SKIP = ["Skip", "தவிர்", "छोड़ें", "ഒഴിവാക്കുക", "বাদ দিন", "છોડો", "ಬಿಟ್ಟುಬಿಡು", "सोडा", "ଛାଡ଼ନ୍ତୁ", "ਛੱਡੋ", "దాటవేయి"];
const HELP = ["How to use", "எப்படி பயன்படுத்துவது", "कैसे इस्तेमाल करें", "എങ്ങനെ ഉപയോഗിക്കാം", "ব্যবহার করার নিয়মাবলী", "કેવી રીતે ઉપયોગ કરવો", "ಬಳಸುವುದು ಹೇಗೆ", "कसे वापरावे", "କିପରି ବ୍ୟବହାର କରିବେ", "ਇਸਤੇਮਾਲ ਕਿਵੇਂ ਕਰੀਏ", "ఎలా ఉపయోగించాలి"];

const text = (map, lang) => map[lang] ?? map["en-IN"];
const seenKey = (key) => `raagTour:${key}`;
let active = null;

function ensureStyles() {
  if (document.querySelector("link[data-tour]")) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = "/static/css/tour.css";
  link.dataset.tour = "1";
  document.head.append(link);
}

const visible = (el) => el && !el.hidden && el.getClientRects().length > 0;

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

function seen(key) {
  return localStorage.getItem(seenKey(key)) === "1";
}

export function tour(key, steps, { lang = storedLanguage("elderLang"), force = false, names = {} } = {}) {
  if (active || (!force && seen(key))) return;
  const list = steps.filter((s) => !s.target || visible(document.querySelector(s.target)));
  const say = (map) => {
    const all = { ...names, elder: names.elder || parentWord(lang) };
    return text(named(map, all), lang);
  };
  if (!list.length) return;
  ensureStyles();
  const ring = el("div", "tour-ring");
  const shade = el("div", "tour-shade");
  const card = el("section", "tour-card");
  card.setAttribute("role", "dialog");
  card.setAttribute("aria-modal", "true");
  card.setAttribute("aria-live", "polite");
  document.body.append(shade, ring, card);
  let index = 0;

  const place = () => {
    const target = list[index].target && document.querySelector(list[index].target);
    shade.hidden = !!target;
    ring.hidden = !target;
    if (!target) return;
    const r = target.getBoundingClientRect();
    Object.assign(ring.style, { top: `${r.top - 8}px`, left: `${r.left - 8}px`, width: `${r.width + 16}px`, height: `${r.height + 16}px` });
  };

  const finish = () => {
    localStorage.setItem(seenKey(key), "1");
    removeEventListener("scroll", place, true);
    removeEventListener("resize", place);
    removeEventListener("keydown", onKey);
    shade.remove();
    ring.remove();
    card.remove();
    active = null;
  };

  const show = (i) => {
    index = i;
    const step = list[i];
    const target = step.target && document.querySelector(step.target);
    if (target) target.scrollIntoView({ block: "center", behavior: "instant" });
    const last = i === list.length - 1;
    card.replaceChildren();
    const head = el("div", "tour-head");
    head.append(el("span", "tour-count", `${i + 1} / ${list.length}`));
    const skip = el("button", "tour-skip", pick(SKIP, lang));
    skip.type = "button";
    skip.onclick = finish;
    if (!last) head.append(skip);
    const dots = el("div", "tour-dots");
    list.forEach((_, d) => dots.append(el("span", d === i ? "on" : "")));
    const nav = el("div", "tour-nav");
    if (i > 0) {
      const back = el("button", "btn", pick(BACK, lang));
      back.type = "button";
      back.onclick = () => show(i - 1);
      nav.append(back);
    }
    const next = el("button", "btn primary", last ? pick(DONE, lang) : pick(NEXT, lang));
    next.type = "button";
    next.onclick = () => (last ? finish() : show(i + 1));
    nav.append(next);
    card.append(head, el("h2", "tour-title", say(step.title)), el("p", "tour-text", say(step.text)), dots, nav);
    place();
    requestAnimationFrame(() => {
      if (target) target.scrollIntoView({ block: "center", behavior: "instant" });
      place();
    });
    next.focus();
  };

  const onKey = (ev) => {
    if (ev.key === "Escape") finish();
  };
  addEventListener("scroll", place, true);
  addEventListener("resize", place);
  addEventListener("keydown", onKey);
  active = {
    finish,
    speak: (next) => {
      lang = next;
      show(index);
    },
  };
  show(0);
}

export function retellTour(lang) {
  active?.speak(lang);
}

export function helpButton(lang, onClick) {
  ensureStyles();
  const button = el("button", "tour-help");
  button.type = "button";
  button.innerHTML = '<span aria-hidden="true">?</span>';
  button.setAttribute("aria-label", pick(HELP, lang));
  button.title = pick(HELP, lang);
  button.addEventListener("click", onClick);
  return button;
}
