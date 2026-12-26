import { $, api, html, join, toast } from "./lib.js";
import { stopSpeaking } from "./talk.js";
import { localName, localize } from "./i18n.js";
import { clock, canRecord, record } from "./recorder.js";
import { VOICE_WORDS } from "./elder-voice.js";

const MAX_STORY_SECONDS = 180;
const WORDS = {
  ...VOICE_WORDS,
  title: ["Tell a story", "ஒரு கதை சொல்லுங்கள்", "एक कहानी सुनाएँ", "ഒരു കഥ പറയൂ", "একটি গল্প বলুন", "એક વાર્તા કહો", "ಒಂದು ಕಥೆ ಹೇಳಿ", "एक गोष्ट सांगा", "ଗୋଟିଏ ଗପ କୁହନ୍ତୁ", "ਇੱਕ ਕਹਾਣੀ ਸੁਣਾਓ", "ఒక కథ చెప్పండి"],
  who: ["Who is this story for?", "இந்தக் கதை யாருக்கு?", "यह कहानी किसके लिए है?", "ഈ കഥ ആർക്കാണ്?", "এই গল্পটি কার জন্য?", "આ વાર્તા કોના માટે છે?", "ಈ ಕಥೆ ಯಾರಿಗಾಗಿ?", "ही गोष्ट कोणासाठी आहे?", "ଏହି ଗପ କାହା ପାଇଁ?", "ਇਹ ਕਹਾਣੀ ਕਿਸ ਲਈ ਹੈ?", "ఈ కథ ఎవరి కోసం?"],
  all: ["All grandchildren", "எல்லா பேரப்பிள்ளைகளுக்கும்", "सभी पोते-पोतियों के लिए", "എല്ലാ കൊച്ചുമക്കൾക്കും", "সব নাতি-নাতনির জন্য", "બધા પૌત્ર-પૌત્રીઓ માટે", "ಎಲ್ಲಾ ಮೊಮ್ಮಕ್ಕಳಿಗೆ", "सर्व नातवंडांसाठी", "ସମସ୍ତ ନାତିନାତୁଣୀଙ୍କ ପାଇଁ", "ਸਾਰੇ ਪੋਤੇ-ਪੋਤੀਆਂ ਲਈ", "అందరు మనవళ్ళకు"],
  hint: ["You can talk for up to 3 minutes.", "3 நிமிடங்கள் வரை பேசலாம்.", "आप 3 मिनट तक बोल सकते हैं।", "3 മിനിറ്റ് വരെ സംസാരിക്കാം.", "৩ মিনিট পর্যন্ত বলতে পারেন।", "3 મિનિટ સુધી બોલી શકો છો.", "3 ನಿಮಿಷಗಳವರೆಗೆ ಮಾತನಾಡಬಹುದು.", "३ मिनिटांपर्यंत बोलू शकता.", "3 ମିନିଟ୍ ପର୍ଯ୍ୟନ୍ତ କହିପାରିବେ।", "3 ਮਿੰਟ ਤੱਕ ਬੋਲ ਸਕਦੇ ਹੋ।", "3 నిమిషాల వరకు మాట్లాడవచ్చు."],
  record: ["Record", "பதிவு செய்", "रिकॉर्ड करें", "റെക്കോർഡ് ചെയ്യുക", "রেকর্ড করুন", "રેકોર્ડ કરો", "ರೆಕಾರ್ಡ್ ಮಾಡಿ", "रेकॉर्ड करा", "ରେକର୍ଡ କରନ୍ତୁ", "ਰਿਕਾਰਡ ਕਰੋ", "రికార్డ్ చేయండి"],
  sentAll: ["Sent to all grandchildren", "எல்லா பேரப்பிள்ளைகளுக்கும் அனுப்பப்பட்டது", "सभी पोते-पोतियों को भेज दिया", "എല്ലാ കൊച്ചുമക്കൾക്കും അയച്ചു", "সব নাতি-নাতনিকে পাঠানো হয়েছে", "બધા પૌત્ર-પૌત્રીઓને મોકલ્યું", "ಎಲ್ಲಾ ಮೊಮ್ಮಕ್ಕಳಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ", "सर्व नातवंडांना पाठवले", "ସମସ୍ତ ନାତିନାତୁଣୀଙ୍କୁ ପଠାଗଲା", "ਸਾਰੇ ਪੋਤੇ-ਪੋਤੀਆਂ ਨੂੰ ਭੇਜਿਆ ਗਿਆ", "అందరు మనవళ్ళకు పంపబడింది"],
};

const view = { token: null, kids: [], target: null, live: null, sent: null };

const tokenOf = () => location.pathname.match(/^\/link\/([^/]+)/)?.[1] ?? localStorage.getItem("elderToken");
const lang = () => localStorage.getItem("elderLang") ?? "ta-IN";
const words = () => localize(WORDS, lang());

function card() {
  let el = document.getElementById("stories");
  if (!el) {
    el = document.createElement("section");
    el.id = "stories";
    el.className = "elder-card story-card";
    const anchor = document.getElementById("voice-notes") ?? document.getElementById("messages");
    if (!anchor) return null;
    anchor.parentNode.insertBefore(el, anchor.nextSibling);
    el.addEventListener("click", onClick);
  }
  return el;
}

function paint(seconds = 0) {
  const el = card();
  if (!el) return;
  const w = words();
  el.hidden = !view.kids.length || !canRecord();
  if (view.live) {
    el.innerHTML = html`<div class="elder-sec-head"><h2>📖 ${w.title}</h2></div>
      <div class="story-live" role="status"><span class="story-dot" aria-hidden="true"></span><strong>${w.recording}</strong><span class="story-time">${clock(seconds)}</span></div>
      <div class="story-actions"><button type="button" class="btn primary story-send" data-story="send">➤ ${w.send}</button><button type="button" class="btn story-cancel" data-story="cancel">${w.cancel}</button></div>`.__html;
    return;
  }
  const ticket = view.sent ? html`<div class="ticket" role="status"><strong>✅ ${view.sent}</strong></div>` : "";
  const chip = (id, label) => html`<button type="button" class="story-chip${view.target === id ? " on" : ""}" data-story="pick" data-id="${id ?? ""}" aria-pressed="${view.target === id}">${label}</button>`;
  el.innerHTML = html`<div class="elder-sec-head"><h2>📖 ${w.title}</h2></div>
    ${ticket}<p class="story-who">${w.who}</p>
    <div class="story-chips">${chip(null, w.all)}${join(view.kids.map((k) => chip(k.id, localName(lang(), k.name))))}</div>
    <button type="button" class="btn primary story-record" data-story="start">🎙️ ${w.record}</button>
    <p class="story-hint">${w.hint}</p>`.__html;
}

async function start() {
  view.sent = null;
  try {
    view.live = await record((s) => {
      const t = card()?.querySelector(".story-time");
      if (t) t.textContent = clock(s);
      if (s >= MAX_STORY_SECONDS && view.live) finish(true);
    }, MAX_STORY_SECONDS);
  } catch (_) {
    view.live = null;
    toast(words().noMic);
  }
  paint();
}

async function finish(send) {
  const live = view.live;
  if (!live) return;
  view.live = null;
  const clip = send ? await live.stop() : await live.cancel();
  paint();
  if (!clip) return;
  try {
    await api(`/v1/link/${view.token}/stories`, { method: "POST", body: { audio: clip.audio, seconds: clip.seconds, for_child_id: view.target } });
    const kid = view.kids.find((k) => k.id === view.target);
    view.sent = kid ? words().sent.replace("{name}", localName(lang(), kid.name)) : words().sentAll;
    paint();
  } catch (err) {
    toast(err.message);
  }
}

function onClick(ev) {
  const b = ev.target.closest("[data-story]");
  if (!b) return;
  stopSpeaking();
  if (b.dataset.story === "pick" && !view.live) {
    view.target = b.dataset.id ? Number(b.dataset.id) : null;
    paint();
  }
  if (b.dataset.story === "start" && !view.live) start();
  if (b.dataset.story === "send") finish(true);
  if (b.dataset.story === "cancel") finish(false);
}

async function load() {
  view.token = tokenOf();
  if (!view.token) return;
  paint();
  try {
    view.kids = await api(`/v1/link/${view.token}/grandchildren`);
  } catch (_) {
    view.kids = [];
  }
  paint();
}

$("#lang")?.addEventListener("change", () => setTimeout(() => !view.live && paint()));
load();
