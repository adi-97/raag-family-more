import { api, html, toast } from "./lib.js";
import { localName, localize } from "./i18n.js";
import { speak } from "./talk.js";

const WORDS = {
  help: ["Help", "உதவி", "मदद", "സഹായം", "সাহায্য", "મદદ", "ಸಹಾಯ", "मदत", "ସାହାଯ୍ୟ", "ਮਦਦ", "సహాయం"],
  sending: ["Telling your family in {n}…", "{n} நொடியில் குடும்பத்துக்குச் சொல்கிறேன்…", "{n} में परिवार को बता रहे हैं…", "{n} നിമിഷത്തിൽ കുടുംബത്തെ അറിയിക്കുന്നു…", "{n} সেকেন্ডে পরিবারকে জানানো হচ্ছে…", "{n} સેકન્ડમાં પરિવારને જણાવીએ છીએ…", "{n} ಸೆಕೆಂಡಿನಲ್ಲಿ ಕುಟುಂಬಕ್ಕೆ ತಿಳಿಸುತ್ತಿದ್ದೇವೆ…", "{n} सेकंदात कुटुंबाला कळवत आहोत…", "{n} ସେକେଣ୍ଡରେ ପରିବାରକୁ ଜଣାଉଛୁ…", "{n} ਸਕਿੰਟ ਵਿੱਚ ਪਰਿਵਾਰ ਨੂੰ ਦੱਸ ਰਹੇ ਹਾਂ…", "{n} సెకన్లలో కుటుంబానికి చెబుతున్నాం…"],
  cancel: ["Cancel", "வேண்டாம்", "रहने दें", "വേണ്ട", "বাতিল করুন", "રદ કરો", "ರದ್ದುಮಾಡು", "रद्द करा", "ବାତିଲ୍ କରନ୍ତୁ", "ਰੱਦ ਕਰੋ", "రద్దు చేయి"],
  told: ["Your family has been told. Help is coming.", "உங்கள் குடும்பத்துக்குச் சொல்லிவிட்டோம். உதவி வருகிறது.", "आपके परिवार को बता दिया है। मदद आ रही है।", "നിങ്ങളുടെ കുടുംബത്തെ അറിയിച്ചു. സഹായം വരുന്നു.", "আপনার পরিবারকে জানানো হয়েছে। সাহায্য আসছে।", "તમારા પરિવારને જણાવી દીધું છે. મદદ આવી રહી છે.", "ನಿಮ್ಮ ಕುಟುಂಬಕ್ಕೆ ತಿಳಿಸಲಾಗಿದೆ. ಸಹಾಯ ಬರುತ್ತಿದೆ.", "तुमच्या कुटुंबाला कळवले आहे. मदत येत आहे.", "ଆପଣଙ୍କ ପରିବାରକୁ ଜଣାଇ ଦିଆଗଲା। ସାହାଯ୍ୟ ଆସୁଛି।", "ਤੁਹਾਡੇ ਪਰਿਵਾਰ ਨੂੰ ਦੱਸ ਦਿੱਤਾ ਹੈ। ਮਦਦ ਆ ਰਹੀ ਹੈ।", "మీ కుటుంబానికి చెప్పాం. సహాయం వస్తోంది."],
  call: ["Call {name}", "{name}-ஐ அழைக்கவும்", "{name} को फ़ोन करें", "{name}-നെ വിളിക്കുക", "{name}-কে ফোন করুন", "{name}ને ફોન કરો", "{name} ಅವರಿಗೆ ಕರೆ ಮಾಡಿ", "{name} ला फोन करा", "{name}ଙ୍କୁ ଫୋନ୍ କରନ୍ତୁ", "{name} ਨੂੰ ਫ਼ੋਨ ਕਰੋ", "{name}కి ఫోన్ చేయండి"],
  emergency: ["Emergency 112", "அவசரம் 112", "आपातकाल 112", "അടിയന്തരം 112", "জরুরি 112", "ઇમરજન્સી 112", "ತುರ್ತು 112", "आणीबाणी 112", "ଜରୁରୀ 112", "ਐਮਰਜੈਂਸੀ 112", "అత్యవసరం 112"],
  close: ["Close", "மூடு", "बंद करें", "അടയ്ക്കുക", "বন্ধ করুন", "બંધ કરો", "ಮುಚ್ಚಿ", "बंद करा", "ବନ୍ଦ କରନ୍ତୁ", "ਬੰਦ ਕਰੋ", "మూసివేయి"],
  failed: ["Could not reach your family. Call 112 if it is urgent.", "குடும்பத்தை அடைய முடியவில்லை. அவசரம் என்றால் 112 அழைக்கவும்.", "परिवार तक नहीं पहुँच पाए। ज़रूरी हो तो 112 पर फ़ोन करें।", "കുടുംബത്തെ ബന്ധപ്പെടാനായില്ല. അടിയന്തരമെങ്കിൽ 112 വിളിക്കുക.", "পরিবারের কাছে পৌঁছানো যায়নি। জরুরি হলে 112-এ ফোন করুন।", "પરિવાર સુધી પહોંચી શક્યા નહીં. તાત્કાલિક હોય તો 112 પર ફોન કરો.", "ಕುಟುಂಬವನ್ನು ತಲುಪಲಾಗಲಿಲ್ಲ. ತುರ್ತು ಇದ್ದರೆ 112 ಗೆ ಕರೆ ಮಾಡಿ.", "कुटुंबापर्यंत पोहोचता आले नाही. तातडीचे असल्यास 112 वर फोन करा.", "ପରିବାର ସହ ଯୋଗାଯୋଗ ହେଲା ନାହିଁ। ଜରୁରୀ ହେଲେ 112 କୁ ଫୋନ୍ କରନ୍ତୁ।", "ਪਰਿਵਾਰ ਤੱਕ ਨਹੀਂ ਪਹੁੰਚ ਸਕੇ। ਜ਼ਰੂਰੀ ਹੋਵੇ ਤਾਂ 112 'ਤੇ ਫ਼ੋਨ ਕਰੋ।", "కుటుంబాన్ని చేరుకోలేకపోయాం. అత్యవసరమైతే 112కి ఫోన్ చేయండి."],
};
const COUNTDOWN = 3;

const view = { token: null, lang: () => "ta-IN", timer: null, button: null, sheet: null };
const words = () => localize(WORDS, view.lang());

function close() {
  clearInterval(view.timer);
  view.timer = null;
  view.sheet.hidden = true;
}

function paint(body) {
  view.sheet.innerHTML = html`<div class="help-panel" role="alertdialog" aria-live="assertive">${body}</div>`.__html;
  view.sheet.hidden = false;
}

function paintCountdown(n) {
  const w = words();
  paint(html`<p class="help-big">🆘 ${w.sending.replace("{n}", n)}</p>
    <button type="button" class="btn help-cancel" data-help="cancel">✕ ${w.cancel}</button>`);
}

function paintSent(res) {
  const w = words();
  const helper = res?.helper;
  const name = helper ? localName(view.lang(), helper.name) : "";
  paint(html`<p class="help-big">${res ? `✅ ${w.told}` : `⚠️ ${w.failed}`}</p>
    ${helper ? html`<a class="btn primary help-call" href="${helper.tel}">📞 ${w.call.replace("{name}", name)}</a>` : ""}
    <a class="btn help-112" href="${res?.emergency ?? "tel:112"}">🚑 ${w.emergency}</a>
    <button type="button" class="btn help-cancel" data-help="cancel">${w.close}</button>`);
  speak(res ? w.told : w.failed, view.lang());
}

async function send() {
  clearInterval(view.timer);
  view.timer = null;
  const res = await api(`/v1/link/${view.token}/help`, { method: "POST" }).catch((err) => {
    toast(err.message);
    return null;
  });
  paintSent(res);
}

function press() {
  if (view.timer) return;
  let left = COUNTDOWN;
  paintCountdown(left);
  view.timer = setInterval(() => {
    left -= 1;
    if (left <= 0) send();
    else paintCountdown(left);
  }, 1000);
}

function label() {
  view.button.innerHTML = html`<span aria-hidden="true">🆘</span> <span>${words().help}</span>`.__html;
}

export function mountHelp(token, lang) {
  view.token = token;
  view.lang = lang;
  if (!view.button) {
    view.button = document.createElement("button");
    view.button.type = "button";
    view.button.className = "help-fab";
    view.button.addEventListener("click", press);
    view.sheet = document.createElement("div");
    view.sheet.className = "help-sheet";
    view.sheet.hidden = true;
    view.sheet.addEventListener("click", (ev) => {
      if (ev.target.closest("[data-help=cancel]")) close();
    });
    document.body.append(view.button, view.sheet);
    document.getElementById("lang")?.addEventListener("change", () => setTimeout(label));
  }
  label();
}
