import { $, api, html, join } from "./lib.js";
import { speak } from "./talk.js";
import { localize } from "./i18n.js";

const WORDS = {
  title: ["Today's news", "இன்றைய செய்திகள்", "आज की खबरें", "ഇന്നത്തെ വാർത്തകൾ", "আজকের খবর", "આજના સમાચાર", "ಇಂದಿನ ಸುದ್ದಿ", "आजच्या बातम्या", "ଆଜିର ଖବର", "ਅੱਜ ਦੀ ਖ਼ਬਰ", "నేటి వార్తలు"],
  open: ["Read more in", "மேலும் படிக்க", "और पढ़ें", "കൂടുതൽ വായിക്കാൻ", "আরও পড়ুন", "વધુ વાંચો", "ಇನ್ನಷ್ಟು ಓದಿ", "अधिक वाचा", "ଅଧିକ ପଢନ୍ତୁ", "ਹੋਰ ਪੜ੍ਹੋ", "మరింత చదవండి"],
  listen: ["Read aloud", "படித்துக் காட்டு", "पढ़कर सुनाएं", "വായിച്ചു കേൾപ്പിക്കൂ", "উচ্চস্বরে পড়ুন", "મોટેથી વાંચો", "ಗಟ್ಟಿಯಾಗಿ ಓದಿ", "मोठ्याने वाचा", "ପାଠ କର", "ਉੱਚੀ ਆਵਾਜ਼ ਵਿੱਚ ਪੜ੍ਹੋ", "గట్టిగా చదవండి"],
  none: ["News is not available right now.", "இப்போது செய்திகள் கிடைக்கவில்லை.", "अभी खबरें उपलब्ध नहीं हैं।", "ഇപ്പോൾ വാർത്തകൾ ലഭ്യമല്ല.", "এই মুহূর্তে কোনো খবর পাওয়া যাচ্ছে না।", "સમાચાર અત્યારે ઉપલબ્ધ નથી.", "ಸುದ್ದಿ ಈಗ ಲಭ್ಯವಿಲ್ಲ.", "सध्या बातम्या उपलब्ध नाहीत.", "ବର୍ତ୍ତମାନ ଖବର ଉପଲବ୍ଧ ନାହିଁ।", "ਖ਼ਬਰਾਂ ਇਸ ਵੇਲੇ ਉਪਲਬਧ ਨਹੀਂ ਹਨ।", "ప్రస్తుతం వార్తలు అందుబాటులో లేవు."],
};
const REFRESH_MS = 15 * 60 * 1000;

const state = { token: null, news: null };
const language = () => localStorage.getItem("elderLang") ?? "ta-IN";
const words = () => localize(WORDS, language());
const tokenOf = () => location.pathname.match(/^\/link\/([^/]+)/)?.[1] ?? localStorage.getItem("elderToken");

function card() {
  let el = $("#news");
  if (!el) {
    el = document.createElement("section");
    el.id = "news";
    el.className = "elder-card news";
    ($("#favourites") ?? $("#contacts-card"))?.after(el);
  }
  return el;
}

const item = (h, i, w) => html`
  <li class="news-item">
    <a href="${h.url}" target="_blank" rel="noopener noreferrer"><strong>${h.title}</strong><small>${h.source}</small></a>
    <button type="button" class="round news-say" data-news-say="${i}" aria-label="${w.listen}">🔊</button>
  </li>`;

function paint() {
  const el = card();
  const news = state.news;
  el.hidden = !news;
  if (!news) return;
  const w = words();
  const list = news.headlines.length ? html`<ol class="news-list">${join(news.headlines.map((h, i) => item(h, i, w)))}</ol>` : html`<p class="muted">${w.none}</p>`;
  el.innerHTML = html`
    <div class="elder-sec-head"><h2>📰 ${w.title}</h2></div>
    ${list}
    <a class="btn primary news-site" href="${news.site.url}" target="_blank" rel="noopener noreferrer">${w.open} ${news.site.name} ↗</a>`.__html;
}

document.addEventListener("click", (ev) => {
  const button = ev.target.closest("[data-news-say]");
  const headline = button && state.news?.headlines[Number(button.dataset.newsSay)];
  if (headline) speak(headline.title, state.news.language);
});

async function load() {
  state.token = tokenOf();
  if (!state.token) return;
  state.news = await api(`/v1/link/${state.token}/news?language=${encodeURIComponent(language())}`).catch(() => state.news);
  paint();
}

$("#lang")?.addEventListener("change", () => setTimeout(load));
load();
setInterval(() => {
  if (!document.hidden) load();
}, REFRESH_MS);
