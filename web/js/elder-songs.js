import { $, api, html, join } from "./lib.js";
import { stopSpeaking } from "./talk.js";
import { localize } from "./i18n.js";

const WORDS = {
  title: ["Your favourites", "உங்களுக்குப் பிடித்தவை", "आपके पसंदीदा", "നിങ്ങളുടെ ഇഷ്ടങ്ങൾ", "আপনার পছন্দের জিনিসপত্র", "તમારા મનપસંદ", "ನಿಮ್ಮ ನೆಚ್ಚಿನವುಗಳು", "तुमच्या आवडीचे", "ତୁମର ପ୍ରିୟ ଜିନିଷ", "ਤੁਹਾਡੀਆਂ ਮਨਪਸੰਦ ਚੀਜ਼ਾਂ", "మీకు ఇష్టమైనవి"],
  playing: ["Now playing", "இப்போது ஒலிக்கிறது", "अभी चल रहा है", "ഇപ്പോൾ കേൾക്കുന്നത്", "এখন চলছে", "હમણાં જ ચાલી રહ્યું છે", "ಈಗ ಪ್ರದರ್ಶನವಾಗುತ್ತಿದೆ", "आता सुरू आहे", "ବର୍ତ୍ତମାନ ଚାଲିଛି", "ਹੁਣ ਚੱਲ ਰਿਹਾ ਹੈ", "ప్రస్తుతం ప్లే అవుతోంది"],
  stop: ["Stop", "நிறுத்து", "रोकें", "നിർത്തുക", "থামো", "થોભો", "ನಿಲ್ಲಿಸು", "थांबा", "ରୁହନ୍ତୁ", "ਰੁਕੋ", "ఆపు"],
};
const KINDS = {
  song: ["Song", "பாடல்", "गाना", "പാട്ട്", "গান", "ગીત", "ಹಾಡು", "गाणे", "ଗୀତ", "ਗਾਣਾ", "పాట"],
  bhajan: ["Bhajan", "பக்தி", "भजन", "ഭജന", "ভজন", "ભજન", "ಭಜನ್", "भजन", "ଭଜନ", "ਭਜਨ", "భజన్"],
  story: ["Story", "கதை", "कहानी", "കഥ", "গল্প", "વાર્તા", "ಕಥೆ", "कथा", "ଗପ", "ਕਹਾਣੀ", "కథ"],
  series: ["Series", "தொடர்", "धारावाहिक", "പരമ്പര", "সিরিজ", "શ્રેણી", "ಸರಣಿ", "मालिका", "ସିରିଜ୍", "ਲੜੀ", "ధారావాహిక"],
  radio: ["Radio", "வானொலி", "रेडियो", "റേഡിയോ", "রেডিও", "રેડિયો", "ರೇಡಿಯೋ", "रेडिओ", "ରେଡିଓ", "ਰੇਡੀਓ", "రేడియో"],
  other: ["Other", "மற்றவை", "अन्य", "മറ്റുള്ളവ", "অন্যান্য", "અન્ય", "ಇತರ", "इतर", "ଅନ୍ୟ", "ਹੋਰ", "ఇతర"],
};
const ICONS = { song: "🎵", bhajan: "🪔", story: "📖", series: "📺", radio: "📻", other: "⭐" };

const state = { token: null, items: [], playing: null };
const words = () => {
  const lang = localStorage.getItem("elderLang");
  return { ...localize(WORDS, lang), kinds: localize(KINDS, lang) };
};
const tokenOf = () => location.pathname.match(/^\/link\/([^/]+)/)?.[1] ?? localStorage.getItem("elderToken");

function card() {
  let el = $("#favourites");
  if (!el) {
    el = document.createElement("section");
    el.id = "favourites";
    el.className = "elder-card favourites";
    $("#contacts-card")?.after(el);
  }
  return el;
}

const tile = (item, w) => html`<button type="button" class="fav-tile${state.playing?.id === item.id ? " on" : ""}" data-fav="${item.id}"><span class="fav-ico" aria-hidden="true">${ICONS[item.kind] ?? ICONS.other}</span><span class="fav-text"><strong>${item.title}</strong><small>${w.kinds[item.kind] ?? w.kinds.other}</small></span><span class="fav-play" aria-hidden="true">${item.video_id ? "▶" : "↗"}</span></button>`;

function player(w) {
  const item = state.playing;
  if (!item) return "";
  const src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(item.video_id)}?autoplay=1&rel=0&playsinline=1`;
  return html`<div class="fav-player"><p class="fav-now">${w.playing}: <strong>${item.title}</strong></p><div class="fav-frame"><iframe src="${src}" title="${item.title}" allow="autoplay; encrypted-media" allowfullscreen></iframe></div><button type="button" class="btn primary fav-stop" data-fav-stop>⏹ ${w.stop}</button></div>`;
}

function paint() {
  const el = card();
  el.hidden = !state.items.length;
  if (!state.items.length) return;
  const w = words();
  el.innerHTML = html`<div class="elder-sec-head"><h2>🎵 ${w.title}</h2></div>${player(w)}<div class="fav-list">${join(state.items.map((i) => tile(i, w)))}</div>`.__html;
}

function play(item) {
  api(`/v1/link/${state.token}/favourites/${item.id}/played`, { method: "POST" }).catch(() => {});
  stopSpeaking();
  if (!item.video_id) {
    window.open(item.url, "_blank", "noopener");
    return;
  }
  state.playing = item;
  paint();
  $("#favourites")?.scrollIntoView({ block: "start", behavior: "smooth" });
}

document.addEventListener("click", (ev) => {
  if (ev.target.closest("[data-fav-stop]")) {
    state.playing = null;
    return paint();
  }
  const button = ev.target.closest("[data-fav]");
  const item = button && state.items.find((i) => String(i.id) === button.dataset.fav);
  if (item) play(item);
});

$("#lang")?.addEventListener("change", () => setTimeout(paint));

async function load() {
  state.token = tokenOf();
  if (!state.token) return;
  state.items = await api(`/v1/link/${state.token}/favourites`).catch(() => []);
  paint();
}

load();
