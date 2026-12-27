import { $, api, esc } from "./lib.js";
import { pick, storedLanguage } from "./languages.js";

const PAIRED_KEY = "raag.paired";
const DIGITS = 6;

const WORDS = {
  ammaTitle: ["Hello! 🙏", "வணக்கம்! 🙏", "नमस्ते! 🙏", "നമസ്കാരം! 🙏", "নমস্কার! 🙏", "નમસ્તે! 🙏", "ನಮಸ್ಕಾರ! 🙏", "नमस्कार! 🙏", "ନମସ୍କାର! 🙏", "ਸਤ ਸ੍ਰੀ ਅਕਾਲ! 🙏", "నమస్కారం! 🙏"],
  ammaAsk: ["Type the number your family gave you", "உங்கள் குடும்பம் கொடுத்த எண்ணைத் தொடுங்கள்", "परिवार ने जो नंबर दिया है, वह दबाइए", "കുടുംബം തന്ന നമ്പർ അമർത്തൂ", "পরিবারের দেওয়া নম্বরটি টিপুন", "પરિવારે આપેલો નંબર દબાવો", "ಕುಟುಂಬ ಕೊಟ್ಟ ಸಂಖ್ಯೆಯನ್ನು ಒತ್ತಿ", "कुटुंबाने दिलेला नंबर दाबा", "ପରିବାର ଦେଇଥିବା ନମ୍ବର ଦବାନ୍ତୁ", "ਪਰਿਵਾਰ ਵੱਲੋਂ ਦਿੱਤਾ ਨੰਬਰ ਦਬਾਓ", "కుటుంబం ఇచ్చిన నంబర్ నొక్కండి"],
  kidTitle: ["Hi there! 🧒", "ஹாய்! 🧒", "हाय! 🧒", "ഹായ്! 🧒", "হাই! 🧒", "હાય! 🧒", "ಹಾಯ್! 🧒", "हाय! 🧒", "ହାଏ! 🧒", "ਹਾਏ! 🧒", "హాయ్! 🧒"],
  kidAsk: ["Ask Mum or Dad for your magic number ✨", "அம்மா அல்லது அப்பாவிடம் உன் மேஜிக் எண்ணைக் கேள் ✨", "मम्मी या पापा से अपना जादुई नंबर पूछो ✨", "അമ്മയോടോ അച്ഛനോടോ നിന്റെ മാജിക് നമ്പർ ചോദിക്കൂ ✨", "মা বা বাবার কাছে তোমার জাদু নম্বর চাও ✨", "મમ્મી કે પપ્પા પાસે તારો જાદુઈ નંબર માંગ ✨", "ಅಮ್ಮ ಅಥವಾ ಅಪ್ಪನನ್ನು ನಿನ್ನ ಮ್ಯಾಜಿಕ್ ಸಂಖ್ಯೆ ಕೇಳು ✨", "आई किंवा बाबांना तुझा जादूचा नंबर विचार ✨", "ମାଆ କିମ୍ବା ବାପାଙ୍କୁ ତୁମ ଯାଦୁ ନମ୍ବର ପଚାର ✨", "ਮੰਮੀ ਜਾਂ ਪਾਪਾ ਤੋਂ ਆਪਣਾ ਜਾਦੂਈ ਨੰਬਰ ਪੁੱਛੋ ✨", "అమ్మ లేదా నాన్నని నీ మ్యాజిక్ నంబర్ అడుగు ✨"],
  wrong: ["That number didn't work. Ask your family for a new one.", "அந்த எண் சரியில்லை. குடும்பத்திடம் புதிய எண்ணைக் கேளுங்கள்.", "यह नंबर नहीं चला। परिवार से नया नंबर माँगिए।", "ആ നമ്പർ ശരിയായില്ല. കുടുംബത്തോട് പുതിയത് ചോദിക്കൂ.", "নম্বরটি কাজ করেনি। পরিবারের কাছে নতুন নম্বর চান।", "એ નંબર ચાલ્યો નહીં. પરિવાર પાસે નવો નંબર માંગો.", "ಆ ಸಂಖ್ಯೆ ಸರಿಯಾಗಲಿಲ್ಲ. ಕುಟುಂಬದಿಂದ ಹೊಸದನ್ನು ಕೇಳಿ.", "तो नंबर चालला नाही. कुटुंबाकडे नवीन नंबर मागा.", "ସେ ନମ୍ବର କାମ କଲା ନାହିଁ। ପରିବାରଠାରୁ ନୂଆ ନମ୍ବର ମାଗନ୍ତୁ।", "ਉਹ ਨੰਬਰ ਨਹੀਂ ਚੱਲਿਆ। ਪਰਿਵਾਰ ਤੋਂ ਨਵਾਂ ਨੰਬਰ ਮੰਗੋ।", "ఆ నంబర్ పని చేయలేదు. కుటుంబాన్ని కొత్తది అడగండి."],
  wait: ["Too many tries. Wait a few minutes and try again.", "பல முறை முயன்றீர்கள். சில நிமிடம் கழித்து மீண்டும் முயலுங்கள்.", "बहुत बार कोशिश हुई। कुछ मिनट बाद फिर कोशिश कीजिए।", "ഒരുപാട് തവണ ശ്രമിച്ചു. കുറച്ച് മിനിറ്റ് കഴിഞ്ഞ് വീണ്ടും ശ്രമിക്കൂ.", "অনেকবার চেষ্টা হয়েছে। কয়েক মিনিট পরে আবার চেষ্টা করুন।", "ઘણી વાર પ્રયાસ થયો. થોડી મિનિટ પછી ફરી પ્રયાસ કરો.", "ತುಂಬಾ ಬಾರಿ ಪ್ರಯತ್ನಿಸಿದಿರಿ. ಕೆಲವು ನಿಮಿಷ ಬಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", "खूप वेळा प्रयत्न झाला. काही मिनिटांनी पुन्हा प्रयत्न करा.", "ବହୁତ ଥର ଚେଷ୍ଟା ହେଲା। କିଛି ମିନିଟ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।", "ਬਹੁਤ ਵਾਰ ਕੋਸ਼ਿਸ਼ ਹੋਈ। ਕੁਝ ਮਿੰਟਾਂ ਬਾਅਦ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।", "చాలా సార్లు ప్రయత్నించారు. కొన్ని నిమిషాల తర్వాత మళ్ళీ ప్రయత్నించండి."],
  opening: ["Opening…", "திறக்கிறது…", "खुल रहा है…", "തുറക്കുന്നു…", "খুলছে…", "ખૂલે છે…", "ತೆರೆಯುತ್ತಿದೆ…", "उघडत आहे…", "ଖୋଲୁଛି…", "ਖੁੱਲ੍ਹ ਰਿਹਾ ਹੈ…", "తెరుస్తోంది…"],
  clear: ["Clear", "அழி", "मिटाएँ", "മായ്ക്കുക", "মুছুন", "ભૂંસો", "ಅಳಿಸಿ", "पुसा", "ଲିଭାନ୍ତୁ", "ਮਿਟਾਓ", "చెరిపివేయి"],
  back: ["← Back", "← பின்செல்", "← वापस", "← തിരികെ", "← ফিরে যান", "← પાછા", "← ಹಿಂದೆ", "← मागे", "← ପଛକୁ", "← ਵਾਪਸ", "← వెనక్కి"],
  choose: ["Who is using Raag?", "Raag-ஐ யார் பயன்படுத்துகிறீர்கள்?", "Raag कौन चला रहा है?", "Raag ആരാണ് ഉപയോഗിക്കുന്നത്?", "Raag কে ব্যবহার করছেন?", "Raag કોણ વાપરે છે?", "Raag ಯಾರು ಬಳಸುತ್ತಿದ್ದಾರೆ?", "Raag कोण वापरत आहे?", "Raag କିଏ ବ୍ୟବହାର କରୁଛନ୍ତି?", "Raag ਕੌਣ ਵਰਤ ਰਿਹਾ ਹੈ?", "Raag ఎవరు వాడుతున్నారు?"],
  parent: ["Parents", "பெற்றோர்", "माता-पिता", "മാതാപിതാക്കൾ", "বাবা-মা", "માતા-પિતા", "ಪೋಷಕರು", "पालक", "ବାପାମା", "ਮਾਪੇ", "తల్లిదండ్రులు"],
  parentHint: ["Sign in with email", "மின்னஞ்சலுடன் உள்நுழையுங்கள்", "ईमेल से साइन इन करें", "ഇമെയിൽ ഉപയോഗിച്ച് സൈൻ ഇൻ ചെയ്യുക", "ইমেল দিয়ে সাইন ইন করুন", "ઈમેલથી સાઇન ઇન કરો", "ಇಮೇಲ್ ಮೂಲಕ ಸೈನ್ ಇನ್ ಮಾಡಿ", "ईमेलने साइन इन करा", "ଇମେଲ୍ ସହ ସାଇନ୍ ଇନ୍ କରନ୍ତୁ", "ਈਮੇਲ ਨਾਲ ਸਾਈਨ ਇਨ ਕਰੋ", "ఇమెయిల్‌తో సైన్ ఇన్ చేయండి"],
  grand: ["Grandparent", "பாட்டி / தாத்தா", "दादी / नानी", "മുത്തശ്ശി / മുത്തശ്ശൻ", "দিদা / দাদু", "દાદી / નાની", "ಅಜ್ಜಿ / ಅಜ್ಜ", "आजी / आजोबा", "ଜେଜେମା / ଜେଜେବାପା", "ਦਾਦੀ / ਨਾਨੀ", "నానమ్మ / తాతయ్య"],
  grandHint: ["Use the number from your family", "குடும்பம் கொடுத்த எண்ணைப் பயன்படுத்துங்கள்", "परिवार का दिया नंबर डालें", "കുടുംബം തന്ന നമ്പർ ഉപയോഗിക്കൂ", "পরিবারের দেওয়া নম্বর দিন", "પરિવારે આપેલો નંબર વાપરો", "ಕುಟುಂಬ ಕೊಟ್ಟ ಸಂಖ್ಯೆ ಬಳಸಿ", "कुटुंबाने दिलेला नंबर वापरा", "ପରିବାର ଦେଇଥିବା ନମ୍ବର ବ୍ୟବହାର କରନ୍ତୁ", "ਪਰਿਵਾਰ ਦਾ ਦਿੱਤਾ ਨੰਬਰ ਵਰਤੋ", "కుటుంబం ఇచ్చిన నంబర్ వాడండి"],
  kid: ["Kids", "குழந்தைகள்", "बच्चे", "കുട്ടികൾ", "বাচ্চারা", "બાળકો", "ಮಕ್ಕಳು", "मुले", "ପିଲାମାନେ", "ਬੱਚੇ", "పిల్లలు"],
  kidHint: ["Your magic number ✨", "உன் மேஜிக் எண் ✨", "तुम्हारा जादुई नंबर ✨", "നിന്റെ മാജിക് നമ്പർ ✨", "তোমার জাদু নম্বর ✨", "તારો જાદુઈ નંબર ✨", "ನಿನ್ನ ಮ್ಯಾಜಿಕ್ ಸಂಖ್ಯೆ ✨", "तुझा जादूचा नंबर ✨", "ତୁମ ଯାଦୁ ନମ୍ବର ✨", "ਤੁਹਾਡਾ ਜਾਦੂਈ ਨੰਬਰ ✨", "నీ మ్యాజిక్ నంబర్ ✨"],
};

const who = location.pathname.split("/").filter(Boolean)[1] ?? "";
const lang = storedLanguage(who === "kid" ? "familyLang" : "elderLang");
const t = (key) => pick(WORDS[key], lang);
const state = { code: "", busy: false, note: "" };

function chooser() {
  document.body.className = "login";
  $("#login").innerHTML = `
    <div class="login-card">
      <img class="login-logo" src="/static/img/raag-mark.png" alt="Raag" width="88" height="88">
      <h1>${esc(t("choose"))}</h1>
      <div class="who-grid">
        <a class="who" href="/"><span aria-hidden="true">👨‍👩‍👧</span><strong>${esc(t("parent"))}</strong><small>${esc(t("parentHint"))}</small></a>
        <a class="who" href="/login/amma"><span aria-hidden="true">👵</span><strong>${esc(t("grand"))}</strong><small>${esc(t("grandHint"))}</small></a>
        <a class="who" href="/login/kid"><span aria-hidden="true">🧒</span><strong>${esc(t("kid"))}</strong><small>${esc(t("kidHint"))}</small></a>
      </div>
    </div>`;
}

function keypad() {
  const kid = who === "kid";
  document.body.className = `login ${kid ? "login-kid" : "login-amma"}`;
  const boxes = Array.from({ length: DIGITS }, (_, i) => `<span class="digit ${state.code[i] ? "filled" : ""}">${esc(state.code[i] ?? "")}</span>`).join("");
  const keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "clear", "0", "del"]
    .map((k) => k === "clear"
      ? `<button type="button" class="key small" data-key="clear">${esc(t("clear"))}</button>`
      : k === "del"
        ? `<button type="button" class="key" data-key="del" aria-label="⌫">⌫</button>`
        : `<button type="button" class="key" data-key="${k}">${k}</button>`)
    .join("");
  $("#login").innerHTML = `
    <div class="login-card">
      <a class="login-back" href="/login">${esc(t("back"))}</a>
      <div class="login-face" aria-hidden="true">${kid ? "🧒" : "👵"}</div>
      <h1>${esc(t(kid ? "kidTitle" : "ammaTitle"))}</h1>
      <p class="login-ask">${esc(t(kid ? "kidAsk" : "ammaAsk"))}</p>
      <div class="digits" aria-live="polite">${boxes}</div>
      <p class="login-note" role="status">${esc(state.note)}</p>
      <div class="keys">${keys}</div>
    </div>`;
}

async function submit() {
  state.busy = true;
  state.note = t("opening");
  keypad();
  try {
    const res = await api("/v1/pair", { method: "POST", body: { code: state.code, kind: who === "kid" ? "kid" : "elder" } });
    localStorage.setItem(PAIRED_KEY, res.path);
    if (res.kind === "elder") localStorage.setItem("elderToken", res.path.split("/").pop());
    location.replace(res.path);
  } catch (err) {
    state.code = "";
    state.note = /many|429/i.test(err.message) ? t("wait") : t("wrong");
    state.busy = false;
    keypad();
  }
}

function press(key) {
  if (state.busy) return;
  if (key === "clear") state.code = "";
  else if (key === "del") state.code = state.code.slice(0, -1);
  else if (state.code.length < DIGITS) state.code += key;
  state.note = "";
  if (state.code.length === DIGITS) return submit();
  keypad();
}

document.addEventListener("click", (ev) => {
  const key = ev.target.closest("[data-key]")?.dataset.key;
  if (key) press(key);
});

document.addEventListener("keydown", (ev) => {
  if (who !== "amma" && who !== "kid") return;
  if (/^\d$/.test(ev.key)) press(ev.key);
  else if (ev.key === "Backspace") press("del");
});

const paired = localStorage.getItem(PAIRED_KEY);
if ((who === "amma" || who === "kid") && paired && paired.startsWith(who === "kid" ? "/kid/" : "/link/")) location.replace(paired);
else if (who === "amma" || who === "kid") keypad();
else chooser();
