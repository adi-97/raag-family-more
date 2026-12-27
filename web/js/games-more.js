import { $, html, join } from "./lib.js";
import { brandName, pick, storedLanguage } from "./languages.js";
import { FROM_KIDS, GAMES_LANG_KEY } from "./games-place.js";
import { helpButton, tour } from "./tour.js";
import { GAMES_TOUR } from "./tours.js";

const LINKS = [
  { icon: "🟩", name: "Wordle", url: "https://www.nytimes.com/games/wordle/index.html",
    note: ["Guess the 5-letter word in 6 tries", "6 முயற்சியில் 5 எழுத்துச் சொல்லைக் கண்டுபிடி", "6 बार में 5 अक्षर का शब्द बूझें", "6 ശ്രമത്തിൽ 5 അക്ഷര വാക്ക് കണ്ടെത്തൂ", "6টি চেষ্টায় 5-অক্ষরের শব্দটি অনুমান করুন", "6 પ્રયત્નોમાં 5-અક્ષરનો શબ્દ ધારી કાઢો", "6 ಪ್ರಯತ್ನಗಳಲ್ಲಿ 5 ಅಕ್ಷರಗಳ ಪದವನ್ನು ಊಹಿಸಿ", "6 प्रयत्नांमध्ये 5 अक्षरी शब्द ओळखा", "6 ଥର ଚେଷ୍ଟା କରି 5 ଅକ୍ଷର ବିଶିଷ୍ଟ ଶବ୍ଦଟି କ’ଣ ଅନୁମାନ କରନ୍ତୁ", "6 ਕੋਸ਼ਿਸ਼ਾਂ ਵਿੱਚ 5-ਅੱਖਰਾਂ ਵਾਲੇ ਸ਼ਬਦ ਦਾ ਅੰਦਾਜ਼ਾ ਲਗਾਓ", "6 ప్రయత్నాలలో 5 అక్షరాల పదాన్ని ఊహించండి"] },
  { icon: "📰", name: "The Mini Crossword", url: "https://www.nytimes.com/crosswords/game/mini",
    note: ["A small crossword, new every day", "தினமும் புதிய சிறிய குறுக்கெழுத்து", "रोज़ नया छोटा क्रॉसवर्ड", "ദിവസവും പുതിയ ചെറിയ ക്രോസ്‌വേഡ്", "একটি ছোট ক্রসওয়ার্ড, প্রতিদিন নতুন", "એક નાનું ક્રોસવર્ડ, દરરોજ નવું", "ಒಂದು ಸಣ್ಣ ಪದಬಂಧ, ಪ್ರತಿದಿನ ಹೊಸತು", "एक लहान शब्दकोडे, दररोज नवीन", "ଏକ ଛୋଟ କ୍ରସୱାର୍ଡ, ପ୍ରତିଦିନ ନୂଆ", "ਇੱਕ ਛੋਟਾ ਕ੍ਰਾਸਵਰਡ, ਹਰ ਰੋਜ਼ ਨਵਾਂ", "ఒక చిన్న క్రాస్‌వర్డ్, ప్రతి రోజు కొత్తగా ఉంటుంది"] },
  { icon: "✏️", name: "The Hindu Crossword", url: "https://www.thehindu.com/crossword/",
    note: ["The newspaper's daily crossword", "நாளிதழின் தினசரி குறுக்கெழுத்து", "अख़बार का रोज़ का क्रॉसवर्ड", "പത്രത്തിന്റെ ദിവസേനയുള്ള ക്രോസ്‌വേഡ്", "সংবাদপত্রের দৈনিক ক্রসওয়ার্ড", "સમાચારપત્રનું દૈનિક ક્રોસવર્ડ", "ಪತ್ರಿಕೆಯ ದಿನಪತ್ರಿಕೆಯ ಕ್ರಾಸ್‌ವರ್ಡ್", "वर्तमानपत्रातील रोजचा शब्दकोडे", "ଖବରକାଗଜର ଦୈନିକ କ୍ରସୱାର୍ଡ", "ਅਖ਼ਬਾਰ ਦਾ ਰੋਜ਼ਾਨਾ ਕ੍ਰਾਸਵਰਡ", "వార్తాపత్రిక యొక్క రోజువారీ క్రాస్‌వర్డ్"] },
];

const HEAD = ["More puzzles online", "இணையத்தில் மேலும் புதிர்கள்", "ऑनलाइन और पहेलियाँ", "ഓൺലൈനിൽ കൂടുതൽ കളികൾ", "আরও ধাঁধা অনলাইনে", "વધુ કોયડાઓ ઓનલાઇન", "ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಹೆಚ್ಚಿನ ಒಗಟುಗಳು", "आणखी कोडी ऑनलाईन", "ଅଧିକ ପଜଲ୍ ଅନଲାଇନରେ", "ਹੋਰ ਬੁਝਾਰਤਾਂ ਆਨਲਾਈਨ", "మరిన్ని పజిల్స్ ఆన్‌లైన్‌లో ఉన్నాయి"];
const lang = () => storedLanguage(GAMES_LANG_KEY);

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
  box.innerHTML = html`<h2>${pick(HEAD, code)}</h2><div class="more-list">${join(LINKS.map((l) => link(l, code)))}</div>`.__html;
  $("#foot-raag").textContent = brandName(code);
  document.title = document.title.replace(/^[^·]+·/, `${brandName(code)} ·`);
  const bar = $(".games-top-bar");
  bar.querySelector(".tour-help")?.remove();
  bar.append(helpButton(code, () => tour("games", GAMES_TOUR, { lang: lang(), force: true })));
}

if (!FROM_KIDS) {
  paint();
  $("#lang").addEventListener("change", () => setTimeout(paint));
  setTimeout(() => tour("games", GAMES_TOUR, { lang: lang() }), 400);
}
