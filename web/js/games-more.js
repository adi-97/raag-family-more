import { $, html, join } from "./lib.js";
import { brandName, storedLanguage } from "./languages.js";
import { helpButton, tour } from "./tour.js";
import { GAMES_TOUR } from "./tours.js";

const LINKS = [
  { icon: "🟩", name: "Wordle", url: "https://www.nytimes.com/games/wordle/index.html",
    note: { "en-IN": "Guess the 5-letter word in 6 tries", "ta-IN": "6 முயற்சியில் 5 எழுத்துச் சொல்லைக் கண்டுபிடி", "hi-IN": "6 बार में 5 अक्षर का शब्द बूझें", "ml-IN": "6 ശ്രമത്തിൽ 5 അക്ഷര വാക്ക് കണ്ടെത്തൂ" } },
  { icon: "📰", name: "The Mini Crossword", url: "https://www.nytimes.com/crosswords/game/mini",
    note: { "en-IN": "A small crossword, new every day", "ta-IN": "தினமும் புதிய சிறிய குறுக்கெழுத்து", "hi-IN": "रोज़ नया छोटा क्रॉसवर्ड", "ml-IN": "ദിവസവും പുതിയ ചെറിയ ക്രോസ്‌വേഡ്" } },
  { icon: "✏️", name: "The Hindu Crossword", url: "https://www.thehindu.com/crossword/",
    note: { "en-IN": "The newspaper's daily crossword", "ta-IN": "நாளிதழின் தினசரி குறுக்கெழுத்து", "hi-IN": "अख़बार का रोज़ का क्रॉसवर्ड", "ml-IN": "പത്രത്തിന്റെ ദിവസേനയുള്ള ക്രോസ്‌വേഡ്" } },
];

const HEAD = { "en-IN": "More puzzles online", "ta-IN": "இணையத்தில் மேலும் புதிர்கள்", "hi-IN": "ऑनलाइन और पहेलियाँ", "ml-IN": "ഓൺലൈനിൽ കൂടുതൽ കളികൾ" };
const AWAY = { "en-IN": "Opens outside Raag", "ta-IN": "ராகத்துக்கு வெளியே திறக்கும்", "hi-IN": "राग के बाहर खुलेगा", "ml-IN": "രാഗത്തിന് പുറത്ത് തുറക്കും" };
const pick = (map, lang) => map[lang] ?? map["en-IN"];
const lang = () => storedLanguage("elderLang");

const link = (l, code) => html`<a class="more-game" href="${l.url}" target="_blank" rel="noopener noreferrer"><span class="more-ico" aria-hidden="true">${l.icon}</span><span class="more-text"><strong>${l.name}</strong><small>${pick(l.note, code)}</small></span><span class="more-away" aria-hidden="true">↗</span></a>`;

function paint() {
  const code = lang();
  let box = $("#more-games");
  if (!box) {
    box = document.createElement("section");
    box.id = "more-games";
    box.className = "more-games";
    $(".games-foot").before(box);
  }
  box.innerHTML = html`<h2>${pick(HEAD, code)}</h2><p class="more-sub">${pick(AWAY, code)}</p><div class="more-list">${join(LINKS.map((l) => link(l, code)))}</div>`.__html;
  $("#foot-raag").textContent = brandName(code);
  document.title = document.title.replace(/^[^·]+·/, `${brandName(code)} ·`);
  const bar = $(".games-top-bar");
  bar.querySelector(".tour-help")?.remove();
  bar.append(helpButton(code, () => tour("games", GAMES_TOUR, { lang: lang(), force: true })));
}

paint();
$("#lang").addEventListener("change", () => setTimeout(paint));
setTimeout(() => tour("games", GAMES_TOUR, { lang: lang() }), 400);
