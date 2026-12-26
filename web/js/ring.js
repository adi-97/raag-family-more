import { api, esc } from "./lib.js";
import { pick } from "./languages.js";
import { canHear, hear, speak, stopSpeaking } from "./talk.js";

const POLL_MS = 10000;
const WORDS = {
  calling: ["Your family's helper is calling", "உங்கள் குடும்ப உதவியாளர் அழைக்கிறார்", "आपके परिवार का सहायक कॉल कर रहा है", "നിങ്ങളുടെ കുടുംബ സഹായി വിളിക്കുന്നു", "আপনার পরিবারের সহায়ক ফোন করছে", "તમારા પરિવારનો સહાયક ફોન કરી રહ્યો છે", "ನಿಮ್ಮ ಕುಟುಂಬದ ಸಹಾಯಕ ಕರೆ ಮಾಡುತ್ತಿದ್ದಾರೆ", "तुमच्या कुटुंबाचा सहाय्यक फोन करत आहे", "ଆପଣଙ୍କ ପରିବାରର ସହାୟକ ଫୋନ୍ କରୁଛନ୍ତି", "ਤੁਹਾਡੇ ਪਰਿਵਾਰ ਦਾ ਸਹਾਇਕ ਫ਼ੋਨ ਕਰ ਰਿਹਾ ਹੈ", "మీ కుటుంబ సహాయకుడు కాల్ చేస్తున్నారు"],
  answer: ["Answer", "பதிலளி", "उठाएँ", "എടുക്കുക", "ধরুন", "ઉપાડો", "ಸ್ವೀಕರಿಸಿ", "उचला", "ଉଠାନ୍ତୁ", "ਚੁੱਕੋ", "ఎత్తండి"],
  later: ["Later", "பிறகு", "बाद में", "പിന്നീട്", "পরে", "પછી", "ನಂತರ", "नंतर", "ପରେ", "ਬਾਅਦ ਵਿੱਚ", "తర్వాత"],
  hangUp: ["Hang up", "அழைப்பை முடி", "कॉल बंद करें", "കോൾ അവസാനിപ്പിക്കുക", "কল কাটুন", "કૉલ બંધ કરો", "ಕರೆ ಮುಗಿಸಿ", "कॉल बंद करा", "କଲ୍ ବନ୍ଦ କରନ୍ତୁ", "ਕਾਲ ਬੰਦ ਕਰੋ", "కాల్ ముగించండి"],
  yes: ["Yes", "ஆமாம்", "हाँ", "അതെ", "হ্যাঁ", "હા", "ಹೌದು", "होय", "ହଁ", "ਹਾਂ", "అవును"],
  no: ["No", "இல்லை", "नहीं", "ഇല്ല", "না", "ના", "ಇಲ್ಲ", "नाही", "ନା", "ਨਹੀਂ", "లేదు"],
  speak: ["Speak", "பேசுங்கள்", "बोलिए", "സംസാരിക്കൂ", "বলুন", "બોલો", "ಮಾತನಾಡಿ", "बोला", "କୁହନ୍ତୁ", "ਬੋਲੋ", "మాట్లాడండి"],
  next: ["Next", "அடுத்து", "आगे", "അടുത്തത്", "পরের", "આગળ", "ಮುಂದೆ", "पुढे", "ପରବର୍ତ୍ତୀ", "ਅੱਗੇ", "తర్వాతి"],
  type: ["Or type here", "அல்லது இங்கே எழுதுங்கள்", "या यहाँ लिखें", "അല്ലെങ്കിൽ ഇവിടെ എഴുതൂ", "অথবা এখানে লিখুন", "અથવા અહીં લખો", "ಅಥವಾ ಇಲ್ಲಿ ಬರೆಯಿರಿ", "किंवा इथे लिहा", "କିମ୍ବା ଏଠାରେ ଲେଖନ୍ତୁ", "ਜਾਂ ਇੱਥੇ ਲਿਖੋ", "లేదా ఇక్కడ రాయండి"],
  unclear: ["Sorry, please say yes or no.", "மன்னிக்கவும், ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள்.", "माफ़ कीजिए, कृपया हाँ या नहीं कहिए।", "ക്ഷമിക്കണം, അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ.", "দুঃখিত, দয়া করে হ্যাঁ বা না বলুন।", "માફ કરશો, કૃપા કરીને હા કે ના કહો.", "ಕ್ಷಮಿಸಿ, ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.", "माफ करा, कृपया होय किंवा नाही सांगा.", "କ୍ଷମା କରନ୍ତୁ, ଦୟାକରି ହଁ କିମ୍ବା ନା କୁହନ୍ତୁ।", "ਮਾਫ਼ ਕਰਨਾ, ਕਿਰਪਾ ਕਰਕੇ ਹਾਂ ਜਾਂ ਨਹੀਂ ਕਹੋ।", "క్షమించండి, దయచేసి అవును లేదా లేదు అని చెప్పండి."],
  ended: ["Thank you. The call has ended.", "நன்றி. அழைப்பு முடிந்தது.", "धन्यवाद। कॉल पूरी हुई।", "നന്ദി. കോൾ അവസാനിച്ചു.", "ধন্যবাদ। কল শেষ হয়েছে।", "આભાર. કૉલ પૂરો થયો.", "ಧನ್ಯವಾದ. ಕರೆ ಮುಗಿಯಿತು.", "धन्यवाद. कॉल संपला.", "ଧନ୍ୟବାଦ। କଲ୍ ଶେଷ ହେଲା।", "ਧੰਨਵਾਦ। ਕਾਲ ਖ਼ਤਮ ਹੋ ਗਈ।", "ధన్యవాదాలు. కాల్ ముగిసింది."],
};

const live = { token: null, lang: () => "ta-IN", call: null, dismissed: new Set(), busy: false, ring: null, answers: {} };
const say = (key) => pick(WORDS[key], live.call?.language ?? live.lang());
const base = () => `/v1/link/${live.token}/call/${live.call.id}`;
const post = (what, body) => api(`${base()}/${what}`, { method: "POST", body });

function overlay() {
  let el = document.getElementById("raag-call");
  if (!el) {
    el = document.createElement("div");
    el.id = "raag-call";
    el.className = "raag-call";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    document.body.append(el);
  }
  return el;
}

function close() {
  stopRinging();
  stopSpeaking();
  document.getElementById("raag-call")?.remove();
  live.call = null;
  live.busy = false;
}

function startRinging() {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const audio = Ctx ? new Ctx() : null;
  const beep = () => {
    navigator.vibrate?.([400, 200, 400]);
    if (!audio) return;
    [0, 0.5].forEach((at) => {
      const tone = audio.createOscillator();
      const gain = audio.createGain();
      tone.frequency.value = 480;
      gain.gain.setValueAtTime(0.0001, audio.currentTime + at);
      gain.gain.exponentialRampToValueAtTime(0.2, audio.currentTime + at + 0.05);
      gain.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + at + 0.4);
      tone.connect(gain).connect(audio.destination);
      tone.start(audio.currentTime + at);
      tone.stop(audio.currentTime + at + 0.45);
    });
  };
  beep();
  live.ring = { timer: setInterval(beep, 2500), audio };
}

function stopRinging() {
  if (!live.ring) return;
  clearInterval(live.ring.timer);
  live.ring.audio?.close().catch(() => {});
  live.ring = null;
  navigator.vibrate?.(0);
}

function showRinging() {
  const el = overlay();
  el.innerHTML = `
    <div class="raag-call-card ringing">
      <div class="raag-call-icon" aria-hidden="true">📞</div>
      <h2>${esc(say("calling"))}</h2>
      <div class="raag-call-buttons">
        <button type="button" class="btn ok big" data-call="answer">${esc(say("answer"))}</button>
        <button type="button" class="btn big" data-call="later">${esc(say("later"))}</button>
      </div>
    </div>`;
  el.onclick = onClick;
  startRinging();
}

function showStep(step, caption) {
  const el = overlay();
  const lang = live.call.language ?? live.lang();
  const asks = step.kind !== "say";
  const options = step.kind === "choice" ? step.answers : step.kind === "reply" ? ["yes", "no"] : [];
  const choices = options.length
    ? options.map((a) => `<button type="button" class="btn big ${a === "yes" ? "ok" : ""}" data-call="pick" data-answer="${esc(a)}">${esc(WORDS[a] ? say(a) : a)}</button>`).join("")
    : "";
  const mic = asks && canHear() ? `<button type="button" class="btn big" data-call="mic">🎙️ ${esc(say("speak"))}</button>` : "";
  const typed = asks && step.kind !== "choice" ? `<form class="raag-call-type" data-call-form><input name="text" lang="${esc(lang)}" placeholder="${esc(say("type"))}" aria-label="${esc(say("type"))}"><button class="btn">➤</button></form>` : "";
  el.innerHTML = `
    <div class="raag-call-card">
      <p class="raag-call-line ${step.who === "family" ? "family" : ""}" lang="${esc(lang)}">${esc(caption)}</p>
      <div class="raag-call-buttons">${choices}${mic}${asks ? `<button type="button" class="btn" data-call="next">${esc(say("next"))}</button>` : ""}</div>
      ${typed}
      <button type="button" class="btn danger raag-call-hangup" data-call="hangup">${esc(say("hangUp"))}</button>
    </div>`;
  el.onclick = onClick;
  el.querySelector("[data-call-form]")?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = new FormData(ev.target).get("text")?.toString().trim();
    if (text) live.resolve?.({ text });
  });
}

async function speakStep(step) {
  const lang = live.call.language ?? live.lang();
  const res = await fetch(`${base()}/speak`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ i: step.i }) }).catch(() => null);
  const said = res?.ok ? decodeURIComponent(res.headers.get("X-Said") ?? "") || step.text : step.text;
  showStep(step, said);
  if (!res?.ok) return bounded(speak(said, lang), said);
  const url = URL.createObjectURL(await res.blob());
  const audio = new Audio(url);
  live.audio = audio;
  await new Promise((done) => {
    audio.onended = audio.onerror = done;
    audio.play().catch(done);
  });
  URL.revokeObjectURL(url);
}

const bounded = (playing, text) => Promise.race([playing, new Promise((done) => setTimeout(done, Math.max(4000, text.length * 90)))]);

function hush() {
  live.audio?.pause();
  stopSpeaking();
}

const waitForAnswer = () => new Promise((resolve) => {
  live.resolve = resolve;
});

function skipped(step) {
  if (!step.ask_if) return false;
  return live.answers[step.ask_if.key] !== step.ask_if.answer;
}

async function askStep(step, first) {
  for (let pending = first; ; pending = waitForAnswer()) {
    const got = await pending;
    hush();
    if (!live.call) return;
    if (got.next) return;
    const result = await post("reply", { i: step.i, text: got.text }).catch(() => null);
    if (!result) return;
    if (result.understood) {
      if (step.key) live.answers[step.key] = result.answer;
      return;
    }
    await bounded(speak(say("unclear"), live.call.language ?? live.lang()), say("unclear"));
  }
}

async function runCall() {
  for (const step of live.call.steps) {
    if (!live.call) return;
    if (skipped(step)) continue;
    const pending = step.kind === "say" ? null : waitForAnswer();
    await Promise.race([speakStep(step), pending].filter(Boolean));
    if (!live.call) return;
    if (pending) await askStep(step, pending);
  }
  await finish();
}

async function finish() {
  if (!live.call) return;
  await post("end").catch(() => null);
  const lang = live.call.language ?? live.lang();
  overlay().innerHTML = `<div class="raag-call-card"><p class="raag-call-line">${esc(say("ended"))}</p></div>`;
  await bounded(speak(say("ended"), lang), say("ended"));
  close();
}

async function onClick(ev) {
  const button = ev.target.closest("[data-call]");
  if (!button || !live.call) return;
  const what = button.dataset.call;
  if (what === "answer") {
    stopRinging();
    const view = await post("answer").catch(() => null);
    if (!view) return close();
    live.call = { ...live.call, ...view };
    runCall();
  } else if (what === "later") {
    live.dismissed.add(live.call.id);
    await post("end").catch(() => null);
    close();
  } else if (what === "hangup") {
    hush();
    const pending = live.resolve;
    live.resolve = null;
    await finish();
    pending?.({ next: true });
  } else if (what === "next") {
    live.resolve?.({ next: true });
  } else if (what === "pick") {
    live.resolve?.({ text: button.dataset.answer });
  } else if (what === "mic") {
    button.classList.add("on");
    const text = await hear(live.call.language ?? live.lang()).catch(() => null);
    button.classList.remove("on");
    if (text) live.resolve?.({ text });
    else await speak(say("unclear"), live.call.language ?? live.lang());
  }
}

async function poll() {
  if (!live.token || live.busy || document.hidden) return;
  const found = await api(`/v1/link/${live.token}/call`).catch(() => null);
  const call = found?.call;
  if (!call) {
    if (live.call && !live.call.answered) close();
    return;
  }
  if (live.call || live.dismissed.has(call.id)) return;
  live.busy = true;
  live.call = call;
  live.answers = {};
  showRinging();
}

export function watchCalls(token, lang) {
  live.token = token;
  live.lang = lang;
  poll();
  if (live.watching) return;
  live.watching = setInterval(poll, POLL_MS);
  document.addEventListener("visibilitychange", poll);
}
