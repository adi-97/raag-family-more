import { $, api, elderToken, html, join } from "./lib.js";
import { stopSpeaking } from "./talk.js";
import { localize } from "./i18n.js";
import { playTracks } from "./elder-music.js";

const WORDS = {
  title: ["Your favourites", "உங்களுக்குப் பிடித்தவை", "आपके पसंदीदा", "നിങ്ങളുടെ ഇഷ്ടങ്ങൾ", "আপনার পছন্দের জিনিসপত্র", "તમારા મનપસંદ", "ನಿಮ್ಮ ನೆಚ್ಚಿನವುಗಳು", "तुमच्या आवडीचे", "ତୁମର ପ୍ରିୟ ଜିନିଷ", "ਤੁਹਾਡੀਆਂ ਮਨਪਸੰਦ ਚੀਜ਼ਾਂ", "మీకు ఇష్టమైనవి"],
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

const state = { token: null, items: [] };
const words = () => {
  const lang = localStorage.getItem("elderLang");
  return { ...localize(WORDS, lang), kinds: localize(KINDS, lang) };
};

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

const tile = (item, w) => html`<button type="button" class="fav-tile${""}" data-fav="${item.id}"><span class="fav-ico" aria-hidden="true">${ICONS[item.kind] ?? ICONS.other}</span><span class="fav-text"><strong>${item.title}</strong><small>${w.kinds[item.kind] ?? w.kinds.other}</small></span><span class="fav-play" aria-hidden="true">${item.video_id ? "▶" : "↗"}</span></button>`;

function paint() {
  const el = card();
  el.hidden = !state.items.length;
  if (!state.items.length) return;
  const w = words();
  el.innerHTML = html`<div class="elder-sec-head"><h2>🎵 ${w.title}</h2></div><div class="fav-list">${join(state.items.map((i) => tile(i, w)))}</div>`.__html;
}

function play(item) {
  api(`/v1/link/${state.token}/favourites/${item.id}/played`, { method: "POST" }).catch(() => {});
  stopSpeaking();
  if (!item.video_id) {
    window.open(item.url, "_blank", "noopener");
    return;
  }
  const queue = state.items.filter((i) => i.video_id && ["song", "bhajan"].includes(i.kind) === ["song", "bhajan"].includes(item.kind));
  playTracks(queue, queue.indexOf(item));
}

document.addEventListener("click", (ev) => {
  const button = ev.target.closest("[data-fav]");
  const item = button && state.items.find((i) => String(i.id) === button.dataset.fav);
  if (item) play(item);
});

$("#lang")?.addEventListener("change", () => setTimeout(paint));

async function load() {
  state.token = elderToken();
  if (!state.token) return;
  state.items = await api(`/v1/link/${state.token}/favourites`).catch(() => []);
  paint();
}

load();
