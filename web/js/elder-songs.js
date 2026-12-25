import { $, api, html, join } from "./lib.js";

const WORDS = {
  "en-IN": { title: "Your favourites", sub: "Tap one to listen", playing: "Now playing", stop: "Stop", kinds: { song: "Song", bhajan: "Bhajan", story: "Story", series: "Series", radio: "Radio", other: "Other" } },
  "ta-IN": { title: "உங்களுக்குப் பிடித்தவை", sub: "கேட்க ஒன்றைத் தொடுங்கள்", playing: "இப்போது ஒலிக்கிறது", stop: "நிறுத்து", kinds: { song: "பாடல்", bhajan: "பக்தி", story: "கதை", series: "தொடர்", radio: "வானொலி", other: "மற்றவை" } },
  "hi-IN": { title: "आपके पसंदीदा", sub: "सुनने के लिए एक छुएँ", playing: "अभी चल रहा है", stop: "रोकें", kinds: { song: "गाना", bhajan: "भजन", story: "कहानी", series: "धारावाहिक", radio: "रेडियो", other: "अन्य" } },
  "ml-IN": { title: "നിങ്ങളുടെ ഇഷ്ടങ്ങൾ", sub: "കേൾക്കാൻ ഒന്ന് തൊടുക", playing: "ഇപ്പോൾ കേൾക്കുന്നത്", stop: "നിർത്തുക", kinds: { song: "പാട്ട്", bhajan: "ഭജന", story: "കഥ", series: "പരമ്പര", radio: "റേഡിയോ", other: "മറ്റുള്ളവ" } },
};
const ICONS = { song: "🎵", bhajan: "🪔", story: "📖", series: "📺", radio: "📻", other: "⭐" };

const state = { token: null, items: [], playing: null };
const words = () => WORDS[localStorage.getItem("elderLang")] ?? WORDS["en-IN"];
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
  el.innerHTML = html`<div class="elder-sec-head"><h2>🎵 ${w.title}</h2><p class="elder-sec-sub">${w.sub}</p></div>${player(w)}<div class="fav-list">${join(state.items.map((i) => tile(i, w)))}</div>`.__html;
}

function play(item) {
  api(`/v1/link/${state.token}/favourites/${item.id}/played`, { method: "POST" }).catch(() => {});
  window.speechSynthesis?.cancel();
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
