import { $, api, html, join, toast } from "./lib.js";
import { speak } from "./talk.js";
import { localize } from "./i18n.js";
import { dateText, speechCode } from "./languages.js";

const WORDS = {
  title: ["My day", "என் நாள்", "मेरा दिन", "എന്റെ ദിവസം", "আমার দিন", "મારો દિવસ", "ನನ್ನ ದಿನ", "माझा दिवस", "ମୋ ଦିନ", "ਮੇਰਾ ਦਿਨ", "నా రోజు"],
  now: ["Now", "இப்போது", "अब", "ഇപ്പോൾ", "এখন", "હવે", "ಈಗ", "आत्ता", "ବର୍ତ୍ତମାନ", "ਹੁਣ", "ఇప్పుడు"],
  high: ["High", "உயர்", "उच्च", "ഉയരം", "উচ্চ", "ઉચ્ચ", "ಹೆಚ್ಚು", "उच्च", "ଉଚ୍ଚ", "ਉੱਚਾ", "హై"],
  low: ["Low", "குறைவாக", "कम", "കുറഞ്ഞത്", "সর্বনিম্ন", "નીચું", "ಕನಿಷ್ಠ", "कमी", "ସର୍ବନିମ୍ନ", "ਘੱਟ", "తక్కువ"],
  rain: ["Chance of rain", "மழை பெய்ய வாய்ப்புள்ளது", "बारिश की संभावना", "മഴ സാധ്യത", "বৃষ্টির সম্ভাবনা আছে", "વરસાદની શક્યતા", "ಮಳೆಯಾಗುವ ಸಂಭವವಿದೆ", "पावसाची शक्यता", "ବର୍ଷା ହେବାର ସମ୍ଭାବନା ଅଛି", "ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ", "వర్షం పడే అవకాశం ఉంది"],
  umbrella: ["Take an umbrella today", "இன்று ஒரு குடை எடுத்துச் செல்லுங்கள்", "आज छाता ले जाओ", "ഇന്ന് കുട കൂടെ കരുതൂ", "আজ একটি ছাতা নিয়ে যান", "આજે છત્રી લઈ જાઓ", "ಇವತ್ತು ಒಂದು ಛತ್ರಿ ತೆಗೆದುಕೊಂಡು ಹೋಗು", "आज छत्री घेऊन जा", "ଆଜି ଏକ ଛତା ନିଅନ୍ତୁ", "ਅੱਜ ਛੱਤਰੀ ਲੈ ਜਾਓ", "ఈ రోజు గొడుగు తీసుకెళ్ళు"],
  hot: ["It will be hot today. Drink plenty of water.", "இன்று வெப்பமாக இருக்கும். நிறைய தண்ணீர் குடியுங்கள்.", "आज गर्मी रहेगी। खूब पानी पिएँ।", "ഇന്ന് ചൂടുള്ള ദിവസമായിരിക്കും. ധാരാളം വെള്ളം കുടിക്കുക.", "আজ গরম থাকবে। প্রচুর জল পান করবে।", "આજે ગરમી રહેશે. પુષ્કળ પાણી પીઓ.", "ಇಂದು ಬಿಸಿಲು ಜಾಸ್ತಿ. ಸಾಕಷ್ಟು ನೀರು ಕುಡಿಯಿರಿ.", "आज उष्णता असेल. भरपूर पाणी प्या.", "ଆଜି ଗରମ ହେବ। ପ୍ରଚୁର ପାଣି ପିଅନ୍ତୁ।", "ਅੱਜ ਗਰਮੀ ਹੋਵੇਗੀ। ਖੂਬ ਪਾਣੀ ਪੀਓ।", "ఈరోజు ఎండ ఎక్కువ. బాగా నీళ్లు తాగండి."],
  clear: ["Clear sky", "தெளிவான வானம்", "साफ़ आसमान", "തെളിഞ്ഞ ആകാശം", "পরিষ্কার আকাশ", "સ્વચ્છ આકાશ", "ಶುಭ್ರ ಆಕಾಶ", "निरभ्र आकाश", "ନିର୍ମଳ ଆକାଶ", "ਸਾਫ਼ ਅਸਮਾਨ", "నిర్మలమైన ఆకాశం"],
  partly: ["Partly cloudy", "பகுதி மேகமூட்டத்துடன்", "आंशिक रूप से बादल छाए रहेंगे", "ഭാഗികമായി മേഘാവൃതം", "আংশিকভাবে মেঘলা", "આંશિક વાદળછાયું", "ಭಾಗಶಃ ಮೋಡ ಕವಿದ ವಾತಾವರಣ", "अंशतः ढगाळ", "ଆଂଶିକ ମେଘୁଆ", "ਅੱਧਾ ਬੱਦਲਵਾਈ", "పాక్షికంగా మేఘావృతమైన"],
  cloudy: ["Cloudy", "மேகமூட்டம்", "बादल", "മേഘാവൃതം", "মেঘলা", "વાદળછાયું", "ಮೋಡ ಕವಿದ", "ढगाळ", "ମେଘୁଆ", "ਬੱਦਲਵਾਈ", "మేఘావృతం"],
  fog: ["Foggy", "பனிமூட்டம்", "कोहरा", "മഞ്ഞുള്ള", "কুয়াশাচ্ছন্ন", "ધુમ્મસ", "ಮಂಜು", "धुके", "କୁହୁଡ଼ି", "ਧੁੰਦਲਾ", "పొగమంచు"],
  wet: ["Rain", "மழை", "बारिश", "മഴ", "বৃষ্টি", "વરસાદ", "ಮಳೆ", "पाऊस", "ବର୍ଷା", "ਮੀਂਹ", "వర్షం"],
  snow: ["Snow", "பனி", "बर्फ", "മഞ്ഞ്", "তুষার", "બરફ", "ಹಿಮ", "बर्फ", "ବରଫ", "ਬਰਫ਼", "మంచు"],
  storm: ["Thunderstorm", "இடியுடன் கூடிய மழை", "आंधी-तूफ़ान", "ഇടിമിന്നലോട് കൂടിയ മഴ", "বজ্রঝড়", "વાવાઝોડું", "ಗುಡುಗು ಸಹಿತ ಮಳೆ", "वादळी पाऊस", "ବଜ୍ରପାତ ସହିତ ଝଡ଼", "ਤੂਫ਼ਾਨ", "ఉరుములతో కూడిన వర్షం"],
  noWeather: ["Weather is not available right now.", "வானிலை இப்போது கிடைக்கவில்லை.", "मौसम की जानकारी अभी उपलब्ध नहीं है।", "കാലാവസ്ഥാ വിവരങ്ങൾ ഇപ്പോൾ ലഭ്യമല്ല.", "এখন আবহাওয়ার খবর পাওয়া যাচ্ছে না।", "હાલમાં હવામાન ઉપલબ્ધ નથી.", "ಹವಾಮಾನದ ಮಾಹಿತಿ ಈಗ ಲಭ್ಯವಿಲ್ಲ.", "हवामान सध्या उपलब्ध नाही.", "ବର୍ତ୍ତମାନ ପାଣିପାଗ ଉପଲବ୍ଧ ନାହିଁ।", "ਮੌਸਮ ਇਸ ਵੇਲੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।", "ప్రస్తుతం వాతావరణం అందుబాటులో లేదు."],
  todo: ["To do", "செய்வதற்கு", "करने के काम", "ചെയ്യാനുള്ളവ", "করণীয়", "કરવાનાં કામ", "ಮಾಡಬೇಕಾದವು", "करण्यासाठी", "କରିବା କାମ", "ਕਰਨ ਲਈ", "చేయడానికి"],
  add: ["Add", "சேர்", "जोड़ें", "ചേർക്കുക", "যোগ করুন", "ઉમેરો", "ಸೇರಿಸಿ", "जोडा", "ଯୋଡ଼ନ୍ତୁ", "ਸ਼ਾਮਲ ਕਰੋ", "చేర్చు"],
  placeholder: ["Add something to do", "ஏதாவது செய்ய சேர்க்கவும்", "कोई काम जोड़ें", "ചെയ്യാനുള്ളത് ചേർക്കൂ", "করার মতো কিছু যোগ করুন", "કરવા માટે કંઈક ઉમેરો", "ಏನನ್ನಾದರೂ ಸೇರಿಸಿ", "काहीतरी करायला जोडा", "କିଛି କରିବାକୁ ଯୋଡନ୍ତୁ", "ਕਰਨ ਲਈ ਕੁਝ ਜੋੜੋ", "చేయాల్సిన పని చేర్చండి"],
  done: ["Mark done", "மார்க் முடிந்தது", "हो गया", "മാർക്ക് പൂർത്തിയായി", "মার্ক সম্পন্ন", "થઈ ગયું", "ಆಯಿತು", "मार्क पूर्ण झाले", "ମାର୍କ ସରିଲା", "ਮਾਰਕ ਨੇ ਕੀਤਾ", "అయిపోయింది"],
  undo: ["Not done yet", "இன்னும் முடியவில்லை", "अभी तक नहीं किया गया है", "ഇതുവരെ പൂർത്തിയായിട്ടില്ല", "এখনও হয়নি", "હજી બાકી છે", "ಇನ್ನೂ ಆಗಿಲ್ಲ", "अजून पूर्ण झाले नाही", "ଏପର୍ଯ୍ୟନ୍ତ ସରିନାହିଁ", "ਅਜੇ ਤੱਕ ਨਹੀਂ ਹੋਇਆ", "ఇంకా పూర్తి కాలేదు"],
  remove: ["Remove", "நீக்கு", "हटाएँ", "നീക്കം ചെയ്യുക", "মুছুন", "દૂર કરો", "ತೆಗೆದುಹಾಕಿ", "काढा", "ହଟାନ୍ତୁ", "ਹਟਾਓ", "తొలగించు"],
  empty: ["Nothing to do. Enjoy your day!", "செய்ய எதுவும் இல்லை. இன்றைய நாளை மகிழ்ச்சியாகக் கழியுங்கள்!", "कुछ नहीं करना है। आपका दिन शुभ हो!", "ചെയ്യാനൊന്നുമില്ല. ദിവസം ആസ്വദിക്കൂ!", "কিছু করার নেই। আপনার দিনটি উপভোগ করুন!", "કરવા માટે કંઈ નથી. તમારો દિવસ આનંદમય રહે!", "ಮಾಡಲು ಏನೂ ಇಲ್ಲ. ದಿನವನ್ನು ಆನಂದಿಸಿ!", "काही काम नाही. तुमचा दिवस आनंदात जावो!", "କିଛି କାମ ନାହିଁ। ଦିନଟି ଉପଭୋଗ କରନ୍ତୁ!", "ਕਰਨ ਲਈ ਕੁਝ ਨਹੀਂ। ਤੁਹਾਡਾ ਦਿਨ ਵਧੀਆ ਰਹੇ!", "ఏమీ లేదు. మీ రోజును ఆనందించండి!"],
  fromFamily: ["from family", "குடும்பத்திலிருந்து", "परिवार की ओर से", "കുടുംബത്തിൽ നിന്ന്", "পরিবার থেকে", "પરિવાર તરફથી", "ಕುಟುಂಬದಿಂದ", "कुटुंबाकडून", "ପରିବାରରୁ", "ਪਰਿਵਾਰ ਵਿੱਚੋਂ", "కుటుంబం నుండి"],
  listen: ["Read aloud", "சத்தமாகப் படியுங்கள்", "पढ़कर सुनाएँ", "വായിച്ചു കേൾപ്പിക്കൂ", "উচ্চস্বরে পড়ুন", "મોટેથી વાંચો", "ಗಟ್ಟಿಯಾಗಿ ಓದಿ", "मोठ्याने वाचा", "ପାଠ କର", "ਪੜ੍ਹ ਕੇ ਸੁਣਾਓ", "గట్టిగా చదవండి"],
  pills: ["My medicines today", "இன்றைய என் மருந்துகள்", "आज की मेरी दवाइयाँ", "ഇന്നത്തെ എന്റെ മരുന്നുകൾ", "আজকের আমার ওষুধ", "આજની મારી દવાઓ", "ಇಂದಿನ ನನ್ನ ಔಷಧಿಗಳು", "आजची माझी औषधे", "ଆଜିର ମୋ ଔଷଧ", "ਅੱਜ ਦੀਆਂ ਮੇਰੀਆਂ ਦਵਾਈਆਂ", "ఈరోజు నా మందులు"],
  took: ["I took it", "எடுத்துக்கொண்டேன்", "मैंने ले ली", "ഞാൻ കഴിച്ചു", "আমি খেয়েছি", "મેં લઈ લીધી", "ನಾನು ತೆಗೆದುಕೊಂಡೆ", "मी घेतले", "ମୁଁ ଖାଇଲି", "ਮੈਂ ਲੈ ਲਈ", "నేను వేసుకున్నాను"],
  taken: ["Taken", "எடுத்தாயிற்று", "ले ली", "കഴിച്ചു", "খাওয়া হয়েছে", "લીધી", "ತೆಗೆದುಕೊಂಡಾಯಿತು", "घेतले", "ଖାଇସାରିଲେ", "ਲੈ ਲਈ", "వేసుకున్నారు"],
  missed: ["Missed", "தவறியது", "छूट गई", "വിട്ടുപോയി", "বাদ পড়েছে", "ચૂકી ગયા", "ತಪ್ಪಿಹೋಯಿತು", "चुकले", "ଛାଡ଼ିଗଲା", "ਖੁੰਝ ਗਈ", "మిస్ అయింది"],
  later: ["Later", "பிறகு", "बाद में", "പിന്നീട്", "পরে", "પછી", "ನಂತರ", "नंतर", "ପରେ", "ਬਾਅਦ ਵਿੱਚ", "తర్వాత"],
  weather: ["Weather", "வானிலை", "मौसम", "കാലാവസ്ഥ", "আবহাওয়া", "હવામાન", "ಹವಾಮಾನ", "हवामान", "ପାଣିପାଗ", "ਮੌਸਮ", "వాతావరణం"],
  care: ["Pets and plants", "செல்லப்பிராணிகளும் செடிகளும்", "पालतू जानवर और पौधे", "വളർത്തുമൃഗങ്ങളും ചെടികളും", "পোষা প্রাণী ও গাছ", "પાલતુ પ્રાણીઓ અને છોડ", "ಸಾಕುಪ್ರಾಣಿಗಳು ಮತ್ತು ಗಿಡಗಳು", "पाळीव प्राणी आणि झाडे", "ପୋଷା ପ୍ରାଣୀ ଓ ଗଛ", "ਪਾਲਤੂ ਜਾਨਵਰ ਅਤੇ ਪੌਦੇ", "పెంపుడు జంతువులు, మొక్కలు"],
  feed: ["Feed {name}", "{name}-க்கு உணவு கொடுங்கள்", "{name} को खाना दें", "{name}-ന് ഭക്ഷണം കൊടുക്കൂ", "{name}-কে খাবার দিন", "{name}ને ખવડાવો", "{name}ಗೆ ಊಟ ಕೊಡಿ", "{name}ला खायला द्या", "{name}କୁ ଖାଇବାକୁ ଦିଅନ୍ତୁ", "{name} ਨੂੰ ਖਾਣਾ ਦਿਓ", "{name}కి ఆహారం పెట్టండి"],
  walk: ["Take {name} for a walk", "{name}-ஐ நடைக்கு அழைத்துச் செல்லுங்கள்", "{name} को टहलाने ले जाएँ", "{name}-നെ നടക്കാൻ കൊണ്ടുപോകൂ", "{name}-কে হাঁটাতে নিয়ে যান", "{name}ને ફરવા લઈ જાઓ", "{name}ನನ್ನು ವಾಕ್‌ಗೆ ಕರೆದುಕೊಂಡು ಹೋಗಿ", "{name}ला फिरायला न्या", "{name}କୁ ବୁଲାଇ ନିଅନ୍ତୁ", "{name} ਨੂੰ ਸੈਰ ਕਰਾਓ", "{name}ని నడకకు తీసుకెళ్లండి"],
  water: ["Water the {name}", "{name}-க்கு தண்ணீர் ஊற்றுங்கள்", "{name} में पानी डालें", "{name}-ന് വെള്ളമൊഴിക്കൂ", "{name}-এ জল দিন", "{name}ને પાણી પાઓ", "{name}ಗೆ ನೀರು ಹಾಕಿ", "{name}ला पाणी घाला", "{name}ରେ ପାଣି ଦିଅନ୍ତୁ", "{name} ਨੂੰ ਪਾਣੀ ਦਿਓ", "{name}కి నీళ్లు పోయండి"],
  didIt: ["Done", "செய்தாயிற்று", "हो गया", "ചെയ്തു", "হয়ে গেছে", "થઈ ગયું", "ಆಯಿತು", "झाले", "ହୋଇଗଲା", "ਹੋ ਗਿਆ", "అయిపోయింది"],
  bark: ["Bow bow!", "லொள் லொள்!", "भौं भौं!", "ബൗ ബൗ!", "ঘেউ ঘেউ!", "ભૌ ભૌ!", "ಬೌ ಬೌ!", "भू भू!", "ଭୁଉ ଭୁଉ!", "ਭੌਂ ਭੌਂ!", "భౌ భౌ!"],
  meow: ["Meow!", "மியாவ்!", "म्याऊँ!", "മ്യാവൂ!", "মিয়াও!", "મ્યાઉં!", "ಮಿಯಾಂವ್!", "म्याँव!", "ମିଆଉଁ!", "ਮਿਆਊਂ!", "మియావ్!"],
};
const DOODLE = { dog: ["/static/img/pet-dog.gif", "bark"], cat: ["/static/img/pet-cat.gif", "meow"], plant: ["/static/img/plant.svg", null] };
const KIND_WORD = { clear: "clear", partly: "partly", cloudy: "cloudy", fog: "fog", rain: "wet", snow: "snow", storm: "storm" };
const CLOCK_MS = 15 * 1000;
const REFRESH_MS = 10 * 60 * 1000;

const state = { token: null, weather: null, todos: [], doses: [], care: [], busy: false };
const language = () => localStorage.getItem("elderLang") ?? "ta-IN";
const words = () => localize(WORDS, language());
const tokenOf = () => location.pathname.match(/^\/link\/([^/]+)/)?.[1] ?? localStorage.getItem("elderToken");
const base = () => `/v1/link/${state.token}`;

function card() {
  let el = $("#today");
  if (!el) {
    el = document.createElement("section");
    el.id = "today";
    el.className = "elder-card today";
    $("#assistant-card")?.after(el);
  }
  return el;
}

function clockText() {
  const now = new Date();
  const code = speechCode(language());
  return {
    time: now.toLocaleTimeString(code, { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }),
    date: dateText(now, language(), true),
  };
}

function weatherLine(w, t) {
  const parts = [`${t[KIND_WORD[w.kind]] ?? ""}`, `${w.now_c}°C`, `${t.high} ${w.high_c}°`, `${t.low} ${w.low_c}°`];
  if (w.rain_chance != null) parts.push(`${t.rain} ${w.rain_chance}%`);
  if (w.umbrella) parts.push(t.umbrella);
  if (w.hot) parts.push(t.hot);
  return parts.join(". ");
}

function weatherBlock(t) {
  const w = state.weather;
  if (!w) return html`<p class="muted">${t.noWeather}</p>`;
  return html`
    <div class="today-weather">
      <span class="today-icon" aria-hidden="true">${w.icon}</span>
      <div class="today-temp"><strong>${w.now_c}°</strong><span>${t[KIND_WORD[w.kind]] ?? ""}</span><small>${w.place} · ${t.high} ${w.high_c}° · ${t.low} ${w.low_c}°</small></div>
      <button type="button" class="round today-say" data-today-say="weather" aria-label="${t.listen}">🔊</button>
    </div>
    ${w.umbrella ? html`<p class="today-tip">☔ ${t.umbrella}</p>` : ""}
    ${w.hot ? html`<p class="today-tip">💧 ${t.hot}</p>` : ""}`;
}

const todoRow = (row, t) => html`
  <li class="todo-item${row.done ? " done" : ""}">
    <button type="button" class="todo-tick" data-todo-done="${row.id}" aria-pressed="${row.done}" aria-label="${row.done ? t.undo : t.done}">${row.done ? "✓" : ""}</button>
    <span class="todo-text">${row.text}${row.added_by_id ? html`<small>${t.fromFamily}</small>` : ""}</span>
    <button type="button" class="round todo-say" data-todo-say="${row.id}" aria-label="${t.listen}">🔊</button>
    <button type="button" class="round todo-remove" data-todo-remove="${row.id}" aria-label="${t.remove}">✕</button>
  </li>`;

function doseState(d, t) {
  if (d.taken) return html`<span class="pill-state ok">✓ ${t.taken}</span>`;
  if (d.can_take) return html`<button type="button" class="btn primary pill-take" data-dose-take="${d.event_id}">✓ ${t.took}</button>`;
  if (d.missed) return html`<span class="pill-state miss">${t.missed}</span>`;
  return html`<span class="pill-state">${t.later}</span>`;
}

function pillBlock(t) {
  if (!state.doses.length) return "";
  return html`
    <h3 class="today-sub">💊 ${t.pills}</h3>
    <ul class="pill-list">${join(state.doses.map((d) => html`
      <li class="pill-item${d.taken ? " done" : ""}">
        <span class="pill-at">${d.at}</span>
        <span class="pill-name">${d.name}${d.instructions ? html`<small>${d.instructions}</small>` : ""}</span>
        ${doseState(d, t)}
      </li>`))}</ul>`;
}

const careTime = (iso) => new Date(iso).toLocaleTimeString(speechCode(language()), { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" });

function careDoodles(t) {
  const kinds = [...new Set(state.care.map((c) => c.species).filter((s) => DOODLE[s]))];
  return html`<div class="pet-doodles">${join(kinds.map((k) => {
    const [src, sound] = DOODLE[k];
    return sound
      ? html`<button type="button" class="pet-doodle" data-pet-sound="1" aria-label="${t[sound]}"><img src="${src}" alt="" width="110" height="110"><span class="pet-say">${t[sound]}</span></button>`
      : html`<span class="pet-doodle plant-doodle"><img src="${src}" alt="" width="110" height="110"></span>`;
  }))}</div>`;
}

function careBlock(t) {
  if (!state.care.length) return "";
  return html`
    <h3 class="today-sub">🐾 ${t.care}</h3>
    ${careDoodles(t)}
    <ul class="pill-list">${join(state.care.map((c) => html`
      <li class="pill-item${c.done ? " done" : ""}">
        <span class="pill-at">${careTime(c.at)}</span>
        <span class="pill-name">${c.icon} ${t[c.what].replace("{name}", c.name)}</span>
        ${c.done ? html`<span class="pill-state ok">✓ ${t.didIt}</span>` : html`<button type="button" class="btn primary pill-take" data-care-done="${c.reminder_id}" data-care-at="${c.at}">✓ ${t.didIt}</button>`}
      </li>`))}</ul>`;
}

function paintClock() {
  const el = $("#today-clock");
  if (!el) return;
  const c = clockText();
  el.querySelector("strong").textContent = c.time;
  el.querySelector("span").textContent = c.date;
}

function paint() {
  const t = words();
  const c = clockText();
  const list = state.todos.length ? html`<ul class="todo-list">${join(state.todos.map((r) => todoRow(r, t)))}</ul>` : html`<p class="muted">${t.empty}</p>`;
  card().innerHTML = html`
    <div class="elder-sec-head"><h2>☀️ ${t.title}</h2></div>
    <div class="today-top">
      <div class="today-clock" id="today-clock"><strong>${c.time}</strong><span>${c.date}</span></div>
      ${weatherBlock(t)}
    </div>
    ${pillBlock(t)}
    ${careBlock(t)}
    <h3 class="today-sub">📝 ${t.todo}</h3>
    ${list}
    <form class="todo-add">
      <input name="text" maxlength="200" autocomplete="off" placeholder="${t.placeholder}" aria-label="${t.placeholder}">
      <button type="submit" class="btn primary">${t.add}</button>
    </form>`.__html;
}

async function send(path, options, reload) {
  if (state.busy) return;
  state.busy = true;
  try {
    await api(`${base()}${path}`, options);
    await reload();
  } catch (err) {
    toast(err.message);
  } finally {
    state.busy = false;
  }
}

const call = (path, options) => send(path, options, loadTodos);

async function loadTodos() {
  state.todos = await api(`${base()}/todos`).catch(() => state.todos);
  paint();
}

async function loadDoses() {
  state.doses = await api(`${base()}/doses`).catch(() => state.doses);
  paint();
}

const takeDose = (id) => send(`/doses/${id}/taken`, { method: "POST" }, loadDoses);

async function loadCare() {
  state.care = await api(`${base()}/pets`).catch(() => state.care);
  paint();
}

const careDone = (id, at) => send("/pets/done", { method: "POST", body: { reminder_id: id, at } }, loadCare);

async function loadWeather() {
  state.weather = (await api(`${base()}/weather`).catch(() => null))?.weather ?? state.weather;
  paint();
}

document.addEventListener("click", (ev) => {
  const target = ev.target.closest("[data-todo-done], [data-todo-remove], [data-todo-say], [data-today-say], [data-dose-take], [data-care-done], [data-pet-sound]");
  if (!target || !state.token) return;
  if (target.dataset.doseTake) return takeDose(Number(target.dataset.doseTake));
  if (target.dataset.careDone) return careDone(Number(target.dataset.careDone), target.dataset.careAt);
  if (target.dataset.petSound) {
    target.classList.remove("speaking");
    void target.offsetWidth;
    return target.classList.add("speaking");
  }
  const { todoDone, todoRemove, todoSay, todaySay } = target.dataset;
  const row = state.todos.find((r) => String(r.id) === (todoDone ?? todoRemove ?? todoSay));
  if (todaySay && state.weather) speak(weatherLine(state.weather, words()), language());
  if (todoSay && row) speak(row.text, language());
  if (todoDone && row) call(`/todos/${row.id}/done`, { method: "POST", body: { done: !row.done } });
  if (todoRemove && row) call(`/todos/${row.id}`, { method: "DELETE" });
});

document.addEventListener("submit", (ev) => {
  const form = ev.target.closest(".todo-add");
  if (!form) return;
  ev.preventDefault();
  const text = form.elements.text.value.trim();
  if (text) call("/todos", { method: "POST", body: { text } });
});

function refresh() {
  loadTodos();
  loadDoses();
  loadCare();
  loadWeather();
}

function load() {
  state.token = tokenOf();
  if (!state.token) return;
  paint();
  refresh();
}

$("#lang")?.addEventListener("change", () => setTimeout(paint));
load();
setInterval(paintClock, CLOCK_MS);
setInterval(() => {
  if (!document.hidden && state.token) {
    refresh();
  }
}, REFRESH_MS);
