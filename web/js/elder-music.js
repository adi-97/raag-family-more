import { $, html } from "./lib.js";
import { localize } from "./i18n.js";

const WORDS = {
  playing: ["Now playing", "இப்போது ஒலிக்கிறது", "अभी चल रहा है", "ഇപ്പോൾ കേൾക്കുന്നത്", "এখন চলছে", "હમણાં વાગી રહ્યું છે", "ಈಗ ಕೇಳುತ್ತಿರುವುದು", "आता वाजत आहे", "ଏବେ ବାଜୁଛି", "ਹੁਣ ਚੱਲ ਰਿਹਾ ਹੈ", "ఇప్పుడు వినిపిస్తోంది"],
  paused: ["Paused", "நிறுத்தி வைக்கப்பட்டது", "रुका हुआ", "നിർത്തിവെച്ചു", "থামানো আছে", "થોભાવ્યું", "ತಡೆಹಿಡಿಯಲಾಗಿದೆ", "थांबवले", "ବିରତ", "ਰੋਕਿਆ ਹੋਇਆ", "ఆపి ఉంచారు"],
  hint: ["Say “next” or “stop the music”", "“அடுத்த பாட்டு” அல்லது “பாட்டை நிறுத்து” என்று சொல்லுங்கள்", "“अगला गाना” या “गाना बंद करो” कहें", "“അടുത്ത പാട്ട്” അല്ലെങ്കിൽ “പാട്ട് നിർത്ത്” എന്ന് പറയൂ", "“পরের গান” বা “গান বন্ধ করো” বলুন", "“આગળનું ગીત” અથવા “ગીત બંધ કરો” કહો", "“ಮುಂದಿನ ಹಾಡು” ಅಥವಾ “ಹಾಡು ನಿಲ್ಲಿಸು” ಎಂದು ಹೇಳಿ", "“पुढचे गाणे” किंवा “गाणे थांबवा” म्हणा", "“ପରବର୍ତ୍ତୀ ଗୀତ” ବା “ଗୀତ ବନ୍ଦ କର” କୁହନ୍ତୁ", "“ਅਗਲਾ ਗੀਤ” ਜਾਂ “ਗੀਤ ਬੰਦ ਕਰੋ” ਕਹੋ", "“తదుపరి పాట” లేదా “పాట ఆపు” అని చెప్పండి"],
  previous: ["Previous", "முந்தையது", "पिछला", "മുമ്പത്തേത്", "আগেরটি", "પાછલું", "ಹಿಂದಿನದು", "मागील", "ପୂର୍ବ", "ਪਿਛਲਾ", "మునుపటిది"],
  next: ["Next", "அடுத்தது", "अगला", "അടുത്തത്", "পরেরটি", "આગળનું", "ಮುಂದಿನದು", "पुढील", "ପରବର୍ତ୍ତୀ", "ਅਗਲਾ", "తదుపరిది"],
  pause: ["Pause", "இடைநிறுத்து", "रोकें", "താൽക്കാലികമായി നിർത്തുക", "বিরতি", "થોભાવો", "ವಿರಾಮ", "थांबवा", "ବିରତି", "ਰੋਕੋ", "విరామం"],
  play: ["Play", "ஒலிக்கவிடு", "चलाएँ", "പ്ലേ ചെയ്യുക", "চালান", "વગાડો", "ಪ್ಲೇ ಮಾಡಿ", "वाजवा", "ବଜାନ୍ତୁ", "ਚਲਾਓ", "ప్లే చేయండి"],
  stop: ["Stop", "நிறுத்து", "बंद करें", "നിർത്തുക", "বন্ধ করুন", "બંધ કરો", "ನಿಲ್ಲಿಸಿ", "बंद करा", "ବନ୍ଦ କରନ୍ତୁ", "ਬੰਦ ਕਰੋ", "ఆపండి"],
};
const API = "https://www.youtube.com/iframe_api";
const LOW = 15;
const FULL = 100;
const state = { tracks: [], index: 0, player: null, paused: false, ducked: false, ready: null };

const words = () => localize(WORDS, localStorage.getItem("elderLang"));
const track = () => state.tracks[state.index];

function api() {
  state.ready ??= new Promise((resolve) => {
    if (window.YT?.Player) return resolve(window.YT);
    const before = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => {
      before?.();
      resolve(window.YT);
    };
    const script = document.createElement("script");
    script.src = API;
    script.onerror = () => resolve(null);
    document.head.append(script);
  });
  return state.ready;
}

function bar() {
  let el = $("#music-bar");
  if (!el) {
    el = document.createElement("section");
    el.id = "music-bar";
    el.className = "music-bar";
    el.setAttribute("aria-live", "polite");
    el.hidden = true;
    el.innerHTML = '<div class="music-frame"><div id="music-player"></div></div><div class="music-info"></div><div class="music-controls"></div>';
    document.body.append(el);
    el.addEventListener("click", onClick);
  }
  return el;
}

function paint() {
  const el = bar();
  const now = track();
  el.hidden = !now;
  document.body.classList.toggle("music-on", Boolean(now));
  if (!now) return;
  const w = words();
  el.querySelector(".music-info").innerHTML = html`<small>${state.paused ? w.paused : w.playing} · ${state.index + 1}/${state.tracks.length}</small><strong>${now.title}</strong><small class="music-hint">🎤 ${w.hint}</small>`.__html;
  el.querySelector(".music-controls").innerHTML = html`
    <button type="button" class="music-btn" data-music="previous" aria-label="${w.previous}" ${state.index ? "" : "disabled"}>⏮</button>
    <button type="button" class="music-btn main" data-music="${state.paused ? "resume" : "pause"}" aria-label="${state.paused ? w.play : w.pause}">${state.paused ? "▶" : "⏸"}</button>
    <button type="button" class="music-btn" data-music="next" aria-label="${w.next}" ${state.index < state.tracks.length - 1 ? "" : "disabled"}>⏭</button>
    <button type="button" class="music-btn stop" data-music="stop" aria-label="${w.stop}">⏹ <span>${w.stop}</span></button>`.__html;
}

function onClick(ev) {
  const b = ev.target.closest("[data-music]");
  if (b) control(b.dataset.music);
}

function volume() {
  state.player?.setVolume?.(state.ducked ? LOW : FULL);
}

async function load() {
  const now = track();
  if (!now) return;
  state.paused = false;
  paint();
  const YT = await api();
  if (!YT || track() !== now) return;
  if (state.player?.loadVideoById) {
    state.player.loadVideoById(now.video_id);
    volume();
    return;
  }
  state.player = new YT.Player("music-player", {
    videoId: now.video_id,
    host: "https://www.youtube-nocookie.com",
    playerVars: { autoplay: 1, playsinline: 1, rel: 0, modestbranding: 1 },
    events: {
      onReady: (e) => {
        volume();
        e.target.playVideo();
      },
      onStateChange: (e) => {
        if (e.data === YT.PlayerState.ENDED) control("next");
        else if (e.data === YT.PlayerState.PAUSED && !state.paused) {
          state.paused = true;
          paint();
        } else if (e.data === YT.PlayerState.PLAYING && state.paused) {
          state.paused = false;
          paint();
        }
      },
      onError: () => control("next"),
    },
  });
}

export const musicOn = () => Boolean(track());
export const musicPlaying = () => Boolean(track()) && !state.paused;

export function playTracks(tracks, start = 0) {
  const usable = (tracks ?? []).filter((t) => t.video_id);
  if (!usable.length) return false;
  state.tracks = usable;
  state.index = Math.min(Math.max(start, 0), usable.length - 1);
  load();
  return true;
}

export function duck(on) {
  state.ducked = on;
  volume();
}

export function control(action) {
  if (!track()) return false;
  if (action === "stop") {
    state.player?.stopVideo?.();
    state.tracks = [];
    state.index = 0;
    state.paused = false;
    paint();
    return true;
  }
  if (action === "pause") {
    state.player?.pauseVideo?.();
    state.paused = true;
  } else if (action === "resume") {
    state.player?.playVideo?.();
    state.paused = false;
  } else if (action === "next" || action === "previous") {
    const to = state.index + (action === "next" ? 1 : -1);
    if (to < 0) return false;
    if (to >= state.tracks.length) return control("stop");
    state.index = to;
    load();
    return true;
  } else {
    return false;
  }
  paint();
  return true;
}

document.addEventListener("raag:voice", (ev) => duck(ev.detail.state === "speaking" || ev.detail.state === "paused"));
document.addEventListener("raag:listening", (ev) => duck(ev.detail.on || ["speaking", "paused"].includes(ev.detail.voice)));
$("#lang")?.addEventListener("change", () => setTimeout(paint));
