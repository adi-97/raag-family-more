import { $, html, toast } from "./lib.js";
import { localize } from "./i18n.js";
import { createListener } from "./listen.js";
import { commandOf, wakeName, withoutWake } from "./voice-commands.js";
import { canHear, pauseSpeaking, resumeSpeaking, speak, spokenText, stopSpeaking, transcribe, voiceState } from "./talk.js";
import { control, musicOn } from "./elder-music.js";

const WORDS = {
  start: ["Talk to me hands-free", "கை தொடாமல் என்னிடம் பேசுங்கள்", "बिना छुए मुझसे बात करें", "തൊടാതെ എന്നോട് സംസാരിക്കൂ", "হাত না লাগিয়ে আমার সঙ্গে কথা বলুন", "હાથ લગાવ્યા વગર મારી સાથે વાત કરો", "ಮುಟ್ಟದೆ ನನ್ನೊಂದಿಗೆ ಮಾತನಾಡಿ", "हात न लावता माझ्याशी बोला", "ନ ଛୁଇଁ ମୋ ସହ କଥା ହୁଅନ୍ତୁ", "ਬਿਨਾਂ ਛੂਹੇ ਮੇਰੇ ਨਾਲ ਗੱਲ ਕਰੋ", "తాకకుండా నాతో మాట్లాడండి"],
  startHint: ["Tap once. After that, just speak.", "ஒருமுறை தொடுங்கள். அதன் பிறகு பேசினால் போதும்.", "एक बार छुएँ। उसके बाद बस बोलिए।", "ഒരു തവണ തൊടൂ. പിന്നെ സംസാരിച്ചാൽ മതി.", "একবার ছুঁয়ে দিন। তারপর শুধু কথা বলুন।", "એક વાર અડો. પછી બસ બોલો.", "ಒಮ್ಮೆ ಮುಟ್ಟಿ. ನಂತರ ಮಾತನಾಡಿದರೆ ಸಾಕು.", "एकदा स्पर्श करा. नंतर फक्त बोला.", "ଥରେ ଛୁଅଁନ୍ତୁ। ତାପରେ କେବଳ କୁହନ୍ତୁ।", "ਇੱਕ ਵਾਰ ਛੂਹੋ। ਫਿਰ ਬੱਸ ਬੋਲੋ।", "ఒక్కసారి తాకండి. తర్వాత మాట్లాడితే చాలు."],
  listening: ["I'm listening. Just speak.", "கேட்கிறேன். பேசுங்கள்.", "मैं सुन रही हूँ। बोलिए।", "ഞാൻ കേൾക്കുന്നു. സംസാരിക്കൂ.", "আমি শুনছি। বলুন।", "હું સાંભળું છું. બોલો.", "ನಾನು ಕೇಳುತ್ತಿದ್ದೇನೆ. ಮಾತನಾಡಿ.", "मी ऐकते आहे. बोला.", "ମୁଁ ଶୁଣୁଛି। କୁହନ୍ତୁ।", "ਮੈਂ ਸੁਣ ਰਹੀ ਹਾਂ। ਬੋਲੋ।", "నేను వింటున్నాను. మాట్లాడండి."],
  wake: ["Say “{assistant}” and then speak", "“{assistant}” என்று சொல்லிவிட்டுப் பேசுங்கள்", "“{assistant}” कहकर बोलिए", "“{assistant}” എന്ന് പറഞ്ഞിട്ട് സംസാരിക്കൂ", "“{assistant}” বলে তারপর বলুন", "“{assistant}” કહીને બોલો", "“{assistant}” ಎಂದು ಹೇಳಿ ಮಾತನಾಡಿ", "“{assistant}” म्हणून बोला", "“{assistant}” କହି ତାପରେ କୁହନ୍ତୁ", "“{assistant}” ਕਹਿ ਕੇ ਬੋਲੋ", "“{assistant}” అని చెప్పి మాట్లాడండి"],
  hearing: ["Hearing you…", "கேட்டுக்கொண்டிருக்கிறேன்…", "सुन रही हूँ…", "കേൾക്കുന്നു…", "শুনছি…", "સાંભળું છું…", "ಕೇಳುತ್ತಿದ್ದೇನೆ…", "ऐकते आहे…", "ଶୁଣୁଛି…", "ਸੁਣ ਰਹੀ ਹਾਂ…", "వింటున్నాను…"],
  thinking: ["One moment…", "ஒரு நொடி…", "एक पल…", "ഒരു നിമിഷം…", "এক মুহূর্ত…", "એક ક્ષણ…", "ಒಂದು ಕ್ಷಣ…", "एक क्षण…", "ଗୋଟେ ମୁହୂର୍ତ୍ତ…", "ਇੱਕ ਪਲ…", "ఒక్క క్షణం…"],
  speaking: ["Say “stop” or “wait” to interrupt me", "நிறுத்த “நிறுத்து” அல்லது “ஒரு நிமிஷம்” என்று சொல்லுங்கள்", "रोकने के लिए “रुको” या “एक मिनट” कहें", "നിർത്താൻ “നിർത്ത്” അല്ലെങ്കിൽ “ഒരു മിനിറ്റ്” എന്ന് പറയൂ", "থামাতে “থামো” বা “এক মিনিট” বলুন", "રોકવા “બંધ કરો” અથવા “એક મિનિટ” કહો", "ನಿಲ್ಲಿಸಲು “ನಿಲ್ಲಿಸು” ಅಥವಾ “ಒಂದು ನಿಮಿಷ” ಎಂದು ಹೇಳಿ", "थांबवण्यासाठी “थांबा” किंवा “एक मिनिट” म्हणा", "ବନ୍ଦ କରିବାକୁ “ବନ୍ଦ କର” ବା “ଗୋଟେ ମିନିଟ୍” କୁହନ୍ତୁ", "ਰੋਕਣ ਲਈ “ਰੁਕੋ” ਜਾਂ “ਇੱਕ ਮਿੰਟ” ਕਹੋ", "ఆపడానికి “ఆపు” లేదా “ఒక్క నిమిషం” అని చెప్పండి"],
  paused: ["Paused. Say “continue” or “stop”.", "நிறுத்தி வைத்தேன். “தொடரு” அல்லது “நிறுத்து” என்று சொல்லுங்கள்.", "रोक दिया। “आगे बोलो” या “बंद करो” कहें।", "നിർത്തിവെച്ചു. “തുടരൂ” അല്ലെങ്കിൽ “നിർത്ത്” എന്ന് പറയൂ.", "থামিয়েছি। “চালিয়ে যাও” বা “থামো” বলুন।", "થોભાવ્યું. “ચાલુ રાખો” અથવા “બંધ કરો” કહો.", "ತಡೆದಿದ್ದೇನೆ. “ಮುಂದುವರಿಸು” ಅಥವಾ “ನಿಲ್ಲಿಸು” ಎಂದು ಹೇಳಿ.", "थांबवले. “पुढे बोला” किंवा “थांबा” म्हणा.", "ବିରତ କଲି। “ଜାରି ରଖ” ବା “ବନ୍ଦ କର” କୁହନ୍ତୁ।", "ਰੋਕ ਦਿੱਤਾ। “ਜਾਰੀ ਰੱਖੋ” ਜਾਂ “ਰੁਕੋ” ਕਹੋ।", "ఆపాను. “కొనసాగించు” లేదా “ఆపు” అని చెప్పండి."],
  yes: ["Yes? I'm listening.", "சொல்லுங்கள், கேட்கிறேன்.", "जी, बताइए।", "പറയൂ, കേൾക്കുന്നു.", "হ্যাঁ, বলুন।", "હા, બોલો.", "ಹೇಳಿ, ಕೇಳುತ್ತಿದ್ದೇನೆ.", "हो, सांगा.", "ହଁ, କୁହନ୍ତୁ।", "ਹਾਂ ਜੀ, ਦੱਸੋ।", "చెప్పండి, వింటున్నాను."],
  bye: ["All right, I'll stop listening. Tap the mic when you need me.", "சரி, கேட்பதை நிறுத்துகிறேன். தேவைப்படும்போது மைக்கைத் தொடுங்கள்.", "ठीक है, अब नहीं सुनूँगी। ज़रूरत हो तो माइक छुएँ।", "ശരി, കേൾക്കുന്നത് നിർത്താം. വേണ്ടപ്പോൾ മൈക്ക് തൊടൂ.", "ঠিক আছে, শোনা বন্ধ করছি। দরকার হলে মাইক ছুঁয়ে দিন।", "સારું, સાંભળવાનું બંધ કરું છું. જરૂર પડે ત્યારે માઇક અડો.", "ಸರಿ, ಕೇಳುವುದನ್ನು ನಿಲ್ಲಿಸುತ್ತೇನೆ. ಬೇಕಾದಾಗ ಮೈಕ್ ಮುಟ್ಟಿ.", "ठीक आहे, ऐकणे थांबवते. गरज लागल्यावर माइकला स्पर्श करा.", "ଠିକ୍ ଅଛି, ଶୁଣିବା ବନ୍ଦ କରୁଛି। ଦରକାର ହେଲେ ମାଇକ୍ ଛୁଅଁନ୍ତୁ।", "ਠੀਕ ਹੈ, ਸੁਣਨਾ ਬੰਦ ਕਰਦੀ ਹਾਂ। ਲੋੜ ਹੋਵੇ ਤਾਂ ਮਾਈਕ ਛੂਹੋ।", "సరే, వినడం ఆపుతాను. అవసరమైనప్పుడు మైక్ తాకండి."],
  off: ["Hands-free is off. Tap the mic to talk.", "கை தொடா முறை அணைக்கப்பட்டது. பேச மைக்கைத் தொடுங்கள்.", "हैंड्स-फ़्री बंद है। बोलने के लिए माइक छुएँ।", "ഹാൻഡ്സ്-ഫ്രീ ഓഫാണ്. സംസാരിക്കാൻ മൈക്ക് തൊടൂ.", "হ্যান্ডস-ফ্রি বন্ধ। কথা বলতে মাইক ছুঁয়ে দিন।", "હેન્ડ્સ-ફ્રી બંધ છે. બોલવા માઇક અડો.", "ಹ್ಯಾಂಡ್ಸ್-ಫ್ರೀ ಆಫ್ ಆಗಿದೆ. ಮಾತನಾಡಲು ಮೈಕ್ ಮುಟ್ಟಿ.", "हँड्स-फ्री बंद आहे. बोलण्यासाठी माइकला स्पर्श करा.", "ହ୍ୟାଣ୍ଡସ୍-ଫ୍ରି ବନ୍ଦ ଅଛି। କଥା ହେବାକୁ ମାଇକ୍ ଛୁଅଁନ୍ତୁ।", "ਹੈਂਡਸ-ਫ੍ਰੀ ਬੰਦ ਹੈ। ਬੋਲਣ ਲਈ ਮਾਈਕ ਛੂਹੋ।", "హ్యాండ్స్-ఫ్రీ ఆఫ్‌లో ఉంది. మాట్లాడటానికి మైక్ తాకండి."],
};
WORDS.talk = ["Talk", "பேசு", "बोलें", "സംസാരിക്കൂ", "বলুন", "બોલો", "ಮಾತನಾಡಿ", "बोला", "କୁହନ୍ତୁ", "ਬੋਲੋ", "మాట్లాడండి"];
WORDS.pause = ["Pause", "நிறுத்து", "रोकें", "നിർത്തൂ", "থামান", "થોભો", "ನಿಲ್ಲಿಸಿ", "थांबा", "ବିରତି", "ਰੋਕੋ", "ఆపండి"];
WORDS.busy = ["The microphone is busy in another app. Close that app and tap Talk again.", "மைக் வேறு ஆப்பில் பயன்பாட்டில் உள்ளது. அந்த ஆப்பை மூடிவிட்டு மீண்டும் பேசு தொடுங்கள்.", "माइक किसी दूसरे ऐप में चल रहा है। उसे बंद करके फिर से बोलें दबाएँ।", "മൈക്ക് മറ്റൊരു ആപ്പിൽ ഉപയോഗത്തിലാണ്. അത് അടച്ച് വീണ്ടും സംസാരിക്കൂ തൊടൂ.", "মাইক অন্য একটি অ্যাপে চলছে। সেটি বন্ধ করে আবার বলুন চাপুন।", "માઇક બીજી ઍપમાં વપરાય છે. તે ઍપ બંધ કરીને ફરી બોલો દબાવો.", "ಮೈಕ್ ಬೇರೆ ಆ್ಯಪ್‌ನಲ್ಲಿ ಬಳಕೆಯಲ್ಲಿದೆ. ಅದನ್ನು ಮುಚ್ಚಿ ಮತ್ತೆ ಮಾತನಾಡಿ ಒತ್ತಿ.", "माइक दुसऱ्या ॲपमध्ये वापरात आहे. ते बंद करून पुन्हा बोला दाबा.", "ମାଇକ୍ ଅନ୍ୟ ଏକ ଆପରେ ବ୍ୟବହାର ହେଉଛି। ତାହା ବନ୍ଦ କରି ପୁଣି କୁହନ୍ତୁ ଦବାନ୍ତୁ।", "ਮਾਈਕ ਕਿਸੇ ਹੋਰ ਐਪ ਵਿੱਚ ਚੱਲ ਰਿਹਾ ਹੈ। ਉਸਨੂੰ ਬੰਦ ਕਰਕੇ ਫਿਰ ਬੋਲੋ ਦਬਾਓ।", "మైక్ వేరే యాప్‌లో వాడుకలో ఉంది. ఆ యాప్ మూసి మళ్ళీ మాట్లాడండి నొక్కండి."];
const KEY = "raag.handsFree";
const CONVERSE_MS = 60000;
const MISSES = 3;
const ECHO = 0.6;

const view = { on: false, starting: false, handling: false, barged: false, lastTalk: 0, misses: 0, hearing: false, busy: 0 };
let opts = null;
let listener = null;

const words = () => localize(WORDS, opts.lang());
const awake = () => Date.now() - view.lastTalk < CONVERSE_MS;
const speechOpen = () => ["speaking", "paused", "thinking"].includes(voiceState());

function statusText() {
  const w = words();
  if (!view.on) return w.off;
  if (view.hearing) return w.hearing;
  if (view.handling) return w.thinking;
  const voice = voiceState();
  if (voice === "paused") return w.paused;
  if (voice === "speaking") return w.speaking;
  return awake() ? w.listening : w.wake.replace("{assistant}", opts.assistant());
}

function paint() {
  const mic = $("#mic");
  mic?.classList.toggle("on", view.on);
  mic?.classList.toggle("hearing", view.hearing);
  mic?.setAttribute("aria-pressed", String(view.on));
  if (mic && opts) {
    const label = view.on ? words().pause : words().talk;
    mic.innerHTML = `<span aria-hidden="true">${view.on ? "⏸" : "🎤"}</span><small>${label}</small>`;
    mic.setAttribute("aria-label", label);
  }
  let el = $("#voice-status");
  if (!el) {
    el = document.createElement("p");
    el.id = "voice-status";
    el.className = "voice-status";
    el.setAttribute("aria-live", "polite");
    $("#composer")?.before(el);
  }
  el.textContent = statusText();
  el.classList.toggle("live", view.on);
  $("#hands-free-start")?.toggleAttribute("hidden", view.on);
}

function mode() {
  if (!listener) return;
  if (!view.on || view.handling || view.busy > 0 || document.querySelector(".raag-call")) listener.setMode("off");
  else listener.setMode(speechOpen() || musicOn() ? "barge" : "idle");
}

function refresh() {
  mode();
  paint();
}

function overlap(heard, spoken) {
  const a = heard.toLowerCase().split(/\s+/).filter((w) => w.length > 1);
  const b = new Set(spoken.toLowerCase().split(/\s+/));
  return a.length > 0 && a.filter((w) => b.has(w)).length / a.length >= ECHO;
}

function missed() {
  view.misses += 1;
  if (view.misses >= MISSES) {
    listener?.harder();
    view.misses = 0;
  }
}

function heard() {
  view.misses = 0;
  listener?.easier();
  view.lastTalk = Date.now();
}

export function tryCommand(text, { fromVoice = false } = {}) {
  const cmd = commandOf(withoutWake(text, [opts.assistant()]));
  if (!cmd) return false;
  const voice = voiceState();
  const speech = ["speaking", "paused", "thinking"].includes(voice);
  const music = musicOn();
  const done = (() => {
    switch (cmd.name) {
      case "sleep":
        if (!fromVoice) return false;
        setOn(false);
        speak(words().bye, opts.lang());
        return true;
      case "stop":
        if (!music && !speech) return false;
        if (music && (cmd.music || !speech)) control("stop");
        if (speech) stopSpeaking();
        return true;
      case "pause":
        if (speech && !cmd.music) return voice === "paused" || pauseSpeaking();
        return music ? control("pause") : false;
      case "resume":
        if (voice === "paused" && !cmd.music) return resumeSpeaking();
        return music ? control("resume") : false;
      case "next":
      case "previous":
        if (!music) return false;
        if (speech) stopSpeaking();
        return control(cmd.name);
      case "repeat":
        if (!spokenText() || cmd.music) return false;
        speak(spokenText(), opts.lang());
        return true;
      default:
        return false;
    }
  })();
  if (done) heard();
  return Boolean(done);
}

function onStart() {
  view.hearing = true;
  view.barged = voiceState() === "speaking" && pauseSpeaking();
  document.dispatchEvent(new CustomEvent("raag:listening", { detail: { on: true, voice: voiceState() } }));
  paint();
}

function onCancel() {
  view.hearing = false;
  if (view.barged && voiceState() === "paused") resumeSpeaking();
  view.barged = false;
  document.dispatchEvent(new CustomEvent("raag:listening", { detail: { on: false, voice: voiceState() } }));
  paint();
}

async function onUtterance(audio) {
  view.hearing = false;
  view.handling = true;
  refresh();
  const text = (await transcribe(audio, opts.lang()).catch(() => null))?.trim() ?? "";
  document.dispatchEvent(new CustomEvent("raag:listening", { detail: { on: false, voice: voiceState() } }));
  const barged = view.barged;
  view.barged = false;
  try {
    await handle(text, barged);
  } finally {
    view.handling = false;
    refresh();
  }
}

async function handle(text, barged) {
  const keepTalking = () => barged && voiceState() === "paused" && resumeSpeaking();
  if (!text || (barged && overlap(text, spokenText()))) {
    keepTalking();
    return missed();
  }
  if (tryCommand(text, { fromVoice: true })) return;
  const named = wakeName(text, [opts.assistant()]);
  if (!awake() && !named) {
    keepTalking();
    return missed();
  }
  const query = named ? withoutWake(text, [opts.assistant()]) : text;
  stopSpeaking();
  heard();
  if (!query) {
    speak(words().yes, opts.lang());
    return;
  }
  await opts.ask(query);
  view.lastTalk = Date.now();
}

async function setOn(on) {
  if (on === view.on || view.starting) return;
  if (!on) {
    view.on = false;
    view.hearing = false;
    listener?.stop();
    localStorage.setItem(KEY, "off");
    return refresh();
  }
  view.starting = true;
  listener ??= createListener({ onStart, onUtterance, onCancel });
  const ok = await listener.start();
  view.starting = false;
  if (ok !== true) {
    toast(ok === "busy" ? words().busy : opts.blocked());
    return refresh();
  }
  view.on = true;
  view.lastTalk = Date.now();
  localStorage.setItem(KEY, "on");
  refresh();
}

function startButton() {
  if ($("#hands-free-start") || localStorage.getItem(KEY) === "off") return;
  const w = words();
  const b = document.createElement("button");
  b.type = "button";
  b.id = "hands-free-start";
  b.className = "hands-free-start";
  b.innerHTML = html`<span aria-hidden="true">🎤</span><span><strong>${w.start}</strong><small>${w.startHint}</small></span>`.__html;
  b.hidden = view.on;
  b.addEventListener("click", () => setOn(true));
  $("#voice-status")?.before(b);
}

async function autoStart() {
  if (localStorage.getItem(KEY) === "off") return;
  const allowed = await navigator.permissions?.query({ name: "microphone" }).then((p) => p.state === "granted").catch(() => false);
  if (allowed && localStorage.getItem(KEY) === "on") setOn(true);
}

export function repaintHandsFree() {
  if (!opts) return;
  paint();
  const b = $("#hands-free-start");
  if (b) {
    b.remove();
    startButton();
  }
}

export function handsFreeOn() {
  return view.on;
}

export function mountHandsFree(options) {
  opts = options;
  const mic = $("#mic");
  if (!canHear()) {
    mic.onclick = () => toast(opts.blocked());
    return;
  }
  mic.onclick = () => setOn(!view.on);
  document.addEventListener("raag:voice", (ev) => {
    if (ev.detail.state === "quiet" && view.on) view.lastTalk = Date.now();
    refresh();
  });
  document.addEventListener("raag:mic-busy", (ev) => {
    view.busy = Math.max(0, view.busy + (ev.detail.on ? 1 : -1));
    refresh();
  });
  new MutationObserver(() => mode()).observe(document.body, { childList: true });
  document.addEventListener("click", () => listener?.resume(), { capture: true });
  setInterval(() => view.on && !view.handling && paint(), 5000);
  paint();
  startButton();
  autoStart();
}
