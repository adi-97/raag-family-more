import { api, html, join, toast } from "./lib.js";
import { stopSpeaking } from "./talk.js";
import { localName, localize } from "./i18n.js";
import { canRecord, clock, record } from "./recorder.js";

export const VOICE_WORDS = {
  title: ["🎙️ Send a voice message", "🎙️ குரல் செய்தி அனுப்ப", "🎙️ आवाज़ में संदेश भेजें", "🎙️ ശബ്ദസന്ദേശം അയയ്ക്കാൻ", "🎙️ একটি ভয়েস মেসেজ পাঠান", "🎙️ વૉઇસ મેસેજ મોકલો", "ಧ್ವನಿ ಸಂದೇಶವನ್ನು ಕಳುಹಿಸಿ", "🎙️ आवाज संदेश पाठवा", "🎙️ ଏକ ଭଏସ୍ ମେସେଜ୍ ପଠାନ୍ତୁ", "🎙️ ਆਵਾਜ਼ ਸੁਨੇਹਾ ਭੇਜੋ", "🎙️ వాయిస్ మెసేజ్ పంపండి"],
  send: ["Send", "அனுப்பு", "भेजें", "അയയ്ക്കുക", "প্রেরণ করুন", "મોકલો", "ಕಳುಹಿಸಿ", "पाठवा", "ପଠାନ୍ତୁ", "ਭੇਜੋ", "పంపండి"],
  cancel: ["Cancel", "வேண்டாம்", "रहने दें", "വേണ്ട", "বাতিল করুন", "રદ કરો", "ರದ್ದುಮಾಡು", "रद्द करा", "ବାତିଲ୍ କରନ୍ତୁ", "ਰੱਦ ਕਰੋ", "రద్దు చేయి"],
  recording: ["Recording", "பதிவாகிறது", "रिकॉर्ड हो रहा है", "റെക്കോർഡ് ചെയ്യുന്നു", "রেকর্ডিং", "રેકોર્ડિંગ", "ರೆಕಾರ್ಡಿಂಗ್", "ध्वनिमुद्रण", "ରେକର୍ଡିଂ", "ਰਿਕਾਰਡਿੰਗ", "రికార్డింగ్"],
  sent: ["Sent to {name}", "{name}க்கு அனுப்பப்பட்டது", "{name} को भेज दिया", "{name}ന് അയച്ചു", "{name} এ পাঠানো হয়েছে", "{name} પર મોકલવામાં આવ્યું", "{name} ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ", "{name} वर पाठवले", "{name} କୁ ପଠାଗଲା", "{name} ਨੂੰ ਭੇਜਿਆ ਗਿਆ", "{name} కు పంపబడింది"],
  noMic: ["Please allow the microphone to record.", "பதிவு செய்ய மைக்கை அனுமதிக்கவும்.", "रिकॉर्ड करने के लिए माइक की अनुमति दें।", "റെക്കോർഡ് ചെയ്യാൻ മൈക്ക് അനുവദിക്കുക.", "অনুগ্রহ করে মাইক্রোফোনটিকে রেকর্ড করার অনুমতি দিন।", "કૃપા કરીને માઇક્રોફોનને રેકોર્ડ કરવાની મંજૂરી આપો.", "ದಯವಿಟ್ಟು ಮೈಕ್ರೊಫೋನ್ ರೆಕಾರ್ಡ್ ಮಾಡಲು ಅನುಮತಿಸಿ.", "कृपया मायक्रोफोन रेकॉर्ड करण्याची परवानगी द्या.", "ଦୟାକରି ମାଇକ୍ରୋଫୋନ୍ ରେକର୍ଡ଼ କରିବାକୁ ଅନୁମତି ଦିଅନ୍ତୁ।", "ਕਿਰਪਾ ਕਰਕੇ ਮਾਈਕ੍ਰੋਫ਼ੋਨ ਨੂੰ ਰਿਕਾਰਡ ਕਰਨ ਦਿਓ।", "దయచేసి మైక్రోఫోన్ రికార్డ్ చేయడానికి అనుమతించండి."],
};

export const REPLY_ROLES = ["me", "adult"];
const view = { token: null, lang: "en-IN", contacts: [], live: null, target: null, sent: null };

const words = () => localize(VOICE_WORDS, view.lang);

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
  el.innerHTML = html`<div class="elder-sec-head"><h2>${w.title}</h2></div>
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

export function replyTo(memberId) {
  if (view.live || !view.contacts.some((c) => c.id === memberId)) return;
  document.querySelector('.book-tab[data-page="voice-notes"]')?.click();
  card().scrollIntoView({ block: "center", behavior: "smooth" });
  start(memberId);
}

export function playVoice(token, postcardId) {
  const audio = new Audio(`/v1/link/${token}/postcards/${postcardId}/audio`);
  stopSpeaking();
  return audio.play().catch(() => {});
}
