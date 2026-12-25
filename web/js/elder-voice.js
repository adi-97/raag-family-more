import { api, html, join, toast } from "./lib.js";
import { localName } from "./i18n.js";
import { canRecord, clock, record } from "./recorder.js";

const WORDS = {
  "en-IN": { title: "🎙️ Send a voice message", sub: "Tap a name, speak, then tap Send", send: "Send", cancel: "Cancel", recording: "Recording", sent: "Sent to {name}", noMic: "Please allow the microphone to record." },
  "ta-IN": { title: "🎙️ குரல் செய்தி அனுப்ப", sub: "பெயரைத் தொட்டு, பேசி, அனுப்பு என்பதைத் தொடவும்", send: "அனுப்பு", cancel: "வேண்டாம்", recording: "பதிவாகிறது", sent: "{name}க்கு அனுப்பப்பட்டது", noMic: "பதிவு செய்ய மைக்கை அனுமதிக்கவும்." },
  "hi-IN": { title: "🎙️ आवाज़ में संदेश भेजें", sub: "नाम छुएँ, बोलें, फिर भेजें दबाएँ", send: "भेजें", cancel: "रहने दें", recording: "रिकॉर्ड हो रहा है", sent: "{name} को भेज दिया", noMic: "रिकॉर्ड करने के लिए माइक की अनुमति दें।" },
  "ml-IN": { title: "🎙️ ശബ്ദസന്ദേശം അയയ്ക്കാൻ", sub: "പേര് തൊട്ട്, സംസാരിച്ച്, അയയ്ക്കുക തൊടുക", send: "അയയ്ക്കുക", cancel: "വേണ്ട", recording: "റെക്കോർഡ് ചെയ്യുന്നു", sent: "{name}ന് അയച്ചു", noMic: "റെക്കോർഡ് ചെയ്യാൻ മൈക്ക് അനുവദിക്കുക." },
};

const REPLY_ROLES = ["me", "adult"];
const view = { token: null, lang: "en-IN", contacts: [], live: null, target: null, sent: null };

const words = () => WORDS[view.lang] ?? WORDS["en-IN"];

function card() {
  let el = document.getElementById("voice-notes");
  if (!el) {
    el = document.createElement("section");
    el.id = "voice-notes";
    el.className = "elder-card voice-notes";
    const anchor = document.getElementById("messages");
    anchor.parentNode.insertBefore(el, anchor.nextSibling);
    el.addEventListener("click", onClick);
  }
  return el;
}

function paint(seconds = 0) {
  const w = words();
  const el = card();
  el.hidden = !view.contacts.length || !canRecord();
  if (view.live) {
    const name = localName(view.lang, view.target.name);
    el.innerHTML = html`<div class="elder-sec-head"><h2>${w.title}</h2></div>
      <div class="vn-live" role="status"><span class="vn-dot" aria-hidden="true"></span><strong>${w.recording} · ${name}</strong><span class="vn-time">${clock(seconds)}</span></div>
      <div class="vn-actions"><button type="button" class="btn primary vn-send" data-vn="send">➤ ${w.send}</button><button type="button" class="btn vn-cancel" data-vn="cancel">${w.cancel}</button></div>`.__html;
    return;
  }
  const ticket = view.sent ? html`<div class="ticket" role="status"><strong>✅ ${w.sent.replace("{name}", view.sent)}</strong></div>` : "";
  el.innerHTML = html`<div class="elder-sec-head"><h2>${w.title}</h2><p class="elder-sec-sub">${w.sub}</p></div>
    ${ticket}<div class="vn-people">${join(view.contacts.map((c) => html`<button type="button" class="vn-person" data-vn="start" data-id="${c.id}">${c.photo_url ? html`<img src="${c.photo_url}" alt="">` : html`<span class="vn-initial" aria-hidden="true">${localName(view.lang, c.name).slice(0, 1)}</span>`}<span>${localName(view.lang, c.name)}</span><span aria-hidden="true">🎙️</span></button>`))}</div>`.__html;
}

async function start(id) {
  view.target = view.contacts.find((c) => c.id === id);
  view.sent = null;
  try {
    view.live = await record((s) => {
      const t = card().querySelector(".vn-time");
      if (t) t.textContent = clock(s);
    });
  } catch (_) {
    view.live = null;
    toast(words().noMic);
  }
  paint();
}

async function finish(send) {
  const live = view.live;
  view.live = null;
  const clip = send ? await live.stop() : await live.cancel();
  paint();
  if (!clip) return;
  try {
    await api(`/v1/link/${view.token}/postcards`, { method: "POST", body: { to_member_id: view.target.id, audio: clip.audio, seconds: clip.seconds } });
    view.sent = localName(view.lang, view.target.name);
    paint();
  } catch (err) {
    toast(err.message);
  }
}

function onClick(ev) {
  const b = ev.target.closest("[data-vn]");
  if (!b) return;
  if (b.dataset.vn === "start" && !view.live) start(Number(b.dataset.id));
  if (b.dataset.vn === "send" && view.live) finish(true);
  if (b.dataset.vn === "cancel" && view.live) finish(false);
}

export function mountVoiceNotes(token, data, lang) {
  view.token = token;
  view.lang = lang;
  view.contacts = (data?.contacts ?? []).filter((c) => REPLY_ROLES.includes(c.role));
  paint();
}

export function playVoice(token, postcardId) {
  const audio = new Audio(`/v1/link/${token}/postcards/${postcardId}/audio`);
  speechSynthesis?.cancel();
  return audio.play().catch(() => {});
}
