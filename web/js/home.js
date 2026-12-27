import { $, AUTH_TOKEN_KEY, api, html, istDate, join, raw, toast, wireMenus } from "./lib.js";
import { helpButton, tour } from "./tour.js";
import { HOME_TOUR } from "./tours.js";
import { applyTheme, chooseTheme, fillPicker, setThemeDefaults } from "./themes.js";
import { brandName, pickerOptions, storedLanguage } from "./languages.js";
import { localName, localize, strings } from "./i18n.js";

const WORDS = {
  overview: ["Overview", "அறிமுகம்", "अवलोकन", "അവലോകനം", "পর্যালোচনা", "ઝાંખી", "ವಿವರಣೆ", "ओव्हरव्ह्यू", "ସମୀକ୍ଷା", "ਸੰਖੇਪ ਜਾਣਕਾਰੀ", "సారాంశం"],
  today: ["Today", "இன்று", "आज", "ഇന്ന്", "আজ", "આજે", "ಇಂದು", "आज", "ଆଜି", "ਅੱਜ", "ఈ రోజు"],
  calls: ["Calls", "அழைப்புகள்", "कॉल", "വിളികൾ", "কলসমূহ", "કોલ્સ", "ಕರೆಗಳು", "कॉल", "କଲ୍", "ਕਾਲਾਂ", "కాల్స్"],
  reminders: ["Reminders", "நினைவூட்டல்கள்", "अनुस्मारक", "ഓർമ്മപ്പെടുത്തലുകൾ", "অনুস্মারক", "યાદીકરણ", "ಜ್ಞಾಪನೆಗಳು", "आठवण करून देणारी माहिती", "ମନେ ପକାଇବାକୁ ଦିଆଯାଉଥିବା ବିଷୟ", "ਯਾਦ ਦਿਵਾਉਣ ਵਾਲੇ", "గుర్తుచేసేవి"],
  medical: ["Medical", "மருத்துவம்", "चिकित्सा", "മെഡിക്കൽ", "মেডিকেল", "તબીબી", "ವೈದ್ಯಕೀಯ", "वैद्यकीय", "ମେଡିକାଲ୍", "ਮੈਡੀਕਲ", "వైద్యం"],
  bills: ["Bills", "பில்கள்", "बिल", "ബില്ലുകൾ", "বিলসমূহ", "બિલ્સ", "ಬಿಲ್‌ಗಳು", "देयके", "ବିଲ୍ସ", "ਬਿੱਲ", "బిల్లులు"],
  expenses: ["Expenses", "செலவுகள்", "खर्चे", "ചെലവുകൾ", "খরচ", "ખર્ચ", "ಖರ್ಚುಗಳು", "खर्च", "ଖର୍ଚ୍ଚ", "ਖਰਚੇ", "ఖర్చులు"],
  orders: ["Orders", "ஆர்டர்கள்", "आदेश", "ഓർഡറുകൾ", "অর্ডারসমূহ", "ઓર્ડર", "ಆದೇಶಗಳು", "ऑर्डर्स", "ଅର୍ଡରଗୁଡ଼ିକ", "ਆਰਡਰ", "ఆర్డర్‌లు"],
  family: ["Family", "குடும்பம்", "परिवार", "കുടുംബം", "পরিবার", "કુટુંબ", "ಕುಟುಂಬ", "कुटुंब", "ପରିବାର", "ਪਰਿਵਾਰ", "కుటుంబం"],
  users: ["Users & access", "பயனர்கள் & அணுகல்", "उपयोगकर्ता और एक्सेस", "ഉപയോക്താക്കളും പ്രവേശനവും", "ব্যবহারকারী ও প্রবেশাধিকার", "વપરાશકર્તાઓ અને પ્રવેશ", "ಬಳಕೆದಾರರು ಮತ್ತು ಪ್ರವೇಶ", "वापरकर्ते आणि प्रवेश", "ଉପଭୋକ୍ତା ଏବଂ ପ୍ରବେଶ", "ਵਰਤੋਂਕਾਰ ਅਤੇ ਪਹੁੰਚ", "వినియోగదారులు & యాక్సెస్"],
  apps: ["Apps", "செயலிகள்", "ऐप्स", "ആപ്ലിക്കേഷനുകൾ", "অ্যাপস", "એપ્સ", "ಅಪ್ಲಿಕೇಶನ್‌ಗಳು", "ॲप्स", "ଆପ୍ସ", "ਐਪਸ", "యాప్స్"],
  voice: ["Voice messages", "குரல் செய்திகள்", "ध्वनि संदेश", "വോയിസ് സന്ദേശങ്ങൾ", "ভয়েস মেসেজ", "વૉઇસ મેસેજ", "ಧ್ವನಿ ಸಂದೇಶಗಳು", "व्हॉइस मेसेजेस", "ଭଏସ୍ ମେସେଜ୍", "ਵੌਇਸ ਸੁਨੇਹੇ", "వాయిస్ మెసేజ్‌లు"],
  herScreen: ["Her screen", "அவளுடைய திரை", "उसकी स्क्रीन", "അവളുടെ സ്ക്രീൻ", "তার পর্দা", "તેણીની સ્ક્રીન", "ಅವಳ ಪರದೆ", "तिचा पडदा", "ତାଙ୍କର ପରଦା", "ਉਸਦੀ ਸਕਰੀਨ", "ఆమె తెర"],
  screenOf: ["{name}'s screen", "{name}-இன் திரை", "{name} की स्क्रीन", "{name}-ൻ്റെ സ്ക്രീൻ", "{name}-এর পর্দা", "{name} ની સ્ક્રીન", "{name} ರ ಪರದೆ", "{name} चा स्क्रीन", "{name}ର ସ୍କ୍ରିନ୍", "{name} ਦੀ ਸਕਰੀਨ", "{name} యొక్క స్క్రీన్"],
  switch: ["Switch user", "பயனரை மாற்று", "उपयोगकर्ता बदलें", "ഉപയോക്താവിനെ മാറ്റുക", "ব্যবহারকারী পরিবর্তন করুন", "વપરાશકર્તા બદલો", "ಬಳಕೆದಾರರನ್ನು ಬದಲಿಸಿ", "वापरकर्ता बदला", "ଉପଭୋକ୍ତା ବଦଳାନ୍ତୁ", "ਯੂਜ਼ਰ ਬਦਲੋ", "వినియోగదారుని మార్చు"],
  theme: ["Theme", "தீம்", "विषयवस्तु", "തീം", "বিষয়বস্তু", "થીમ", "ವಿಷಯ", "थीम", "ଥିମ୍", "ਥੀਮ", "థీమ్"],
  signIn: ["Sign in", "உள்நுழைக", "साइन इन करें", "സൈൻ ഇൻ ചെയ്യുക", "সাইন ইন করুন", "સાઇન ઇન કરો", "ಸೈನ್ ಇನ್ ಮಾಡಿ", "साइन इन करा", "ସାଇନ୍ ଇନ୍ କରନ୍ତୁ", "ਸਾਈਨ ਇਨ ਕਰੋ", "సైన్ ఇన్ చేయండి"],
  signOut: ["Sign out", "வெளியேறு", "साइन आउट करें", "സൈൻ ഔട്ട് ചെയ്യുക", "সাইন আউট করুন", "સાઇન આઉટ કરો", "ಸೈನ್ ಔಟ್ ಮಾಡಿ", "साइन आउट करा", "ସାଇନ୍ ଆଉଟ୍ କରନ୍ତୁ", "ਸਾਈਨ ਆਊਟ ਕਰੋ", "సైన్ అవుట్ చేయండి"],
  signedOut: ["Signed out.", "வெளியேற்றப்பட்டார்.", "साइन आउट किया गया।", "സൈൻ ഔട്ട് ചെയ്തു.", "সাইন আউট করা হয়েছে।", "સાઇન આઉટ કર્યું.", "ಸೈನ್ ಔಟ್ ಮಾಡಲಾಗಿದೆ.", "साइन आउट केले.", "ସାଇନ୍ ଆଉଟ୍ ହେଲା।", "ਸਾਈਨ ਆਊਟ ਕੀਤਾ ਗਿਆ।", "సైన్ అవుట్ చేయబడింది."],
  start: ["Start demo family", "டெமோ குடும்பத்தைத் தொடங்குங்கள்", "डेमो परिवार शुरू करें", "കുടുംബ ഡെമോ ആരംഭിക്കുക", "ডেমো পরিবার শুরু করুন", "ડેમો પરિવાર શરૂ કરો", "ಕುಟುಂಬದ ಡೆಮೊವನ್ನು ಪ್ರಾರಂಭಿಸಿ", "डेमो कुटुंब सुरू करा", "ପରିବାର ଡେମୋ ଆରମ୍ଭ କରନ୍ତୁ", "ਪਰਿਵਾਰਕ ਡੈਮੋ ਸ਼ੁਰੂ ਕਰੋ", "డెమో కుటుంబాన్ని ప్రారంభించండి"],
  reset: ["Reset demo family", "டெமோ குடும்பத்தை மீட்டமைக்கவும்", "डेमो परिवार को रीसेट करें", "ഡെമോ കുടുംബം പുനഃസ്ഥാപിക്കുക", "ডেমো পরিবার রিসেট করুন", "ડેમો પરિવારને ફરીથી સેટ કરો", "ಮರುಹೊಂದಿಸಿ ಡೆಮೊ ಕುಟುಂಬ", "डेमो कुटुंब रीसेट करा", "ପୁନଃ ସେଟ୍ ଡେମୋ ପରିବାର", "ਪਰਿਵਾਰਕ ਡੈਮੋ ਰੀਸੈੱਟ ਕਰੋ", "డెమో కుటుంబాన్ని రీసెట్ చేయండి"],
  who: ["Who is using this phone?", "யார் இந்த தொலைபேசியைப் பயன்படுத்துகிறார்கள்?", "यह फ़ोन कौन इस्तेमाल कर रही है?", "ആരാണ് ഈ ഫോൺ ഉപയോഗിക്കുന്നത്?", "এই ফোনটি কে ব্যবহার করছে?", "આ ફોન કોણ વાપરી રહી છે?", "ಈ ಫೋನ್ ಅನ್ನು ಯಾರು ಬಳಸುತ್ತಿದ್ದಾರೆ?", "हा फोन कोण वापरत आहे?", "ଏହି ଫୋନ୍ କିଏ ବ୍ୟବହାର କରୁଛି?", "ਇਹ ਫ਼ੋਨ ਕੌਣ ਵਰਤ ਰਹੀ ਹੈ?", "ఈ ఫోన్ ఎవరు వాడుతున్నారు?"],
  admin: ["Family admin", "குடும்ப நிர்வாகி", "परिवार व्यवस्थापक", "കുടുംബ അഡ്മിൻ", "পরিবার প্রশাসক", "પરિવાર સંચાલક", "ಕುಟುಂಬ ನಿರ್ವಾಹಕಿ", "कुटुंब प्रशासक", "ପରିବାର ପ୍ରଶାସିକା", "ਪਰਿਵਾਰਕ ਪ੍ਰਬੰਧਕ", "కుటుంబ నిర్వాహకురాలు"],
  grand: ["Grandparent", "தாத்தா/பாட்டி", "दादी/नानी", "മുത്തശ്ശി/മുത്തശ്ശി (അമ്മൂമ്മ/മുത്തശ്ശി)", "দাদী/দিদা/নানী/ঠাকুমা", "દાદી/નાની", "ಅಜ್ಜಿ/ಅಜ್ಜಿ", "आजी/आजी आई", "ଜେଜେମା/ଜେଜେମା'", "ਦਾਦੀ/ਨਾਨੀ", "తాతయ్య/నానమ్మ"],
  tagline: ["Where care sounds like family.", "அங்கு கவனிப்பு என்பது குடும்பம் போல ஒலிக்கிறது.", "जहाँ देखभाल परिवार जैसी लगती है।", "കരുതൽ ഒരു കുടുംബം പോലെ തോന്നുന്നിടത്ത്.", "যেখানে যত্নকে পরিবারের মতো মনে হয়।", "જ્યાં સંભાળ પરિવાર જેવી લાગે છે.", "ಯಾವಲ್ಲಿ ಕಾಳಜಿಯು ಕುಟುಂಬದಂತೆ ಭಾಸವಾಗುತ್ತದೆಯೋ.", "जिथे काळजी कुटुंबासारखी वाटते.", "ଯେଉଁଠାରେ ଯତ୍ନ ପରିବାର ପରି ଶୁଣାଯାଏ।", "ਜਿੱਥੇ ਦੇਖਭਾਲ ਪਰਿਵਾਰ ਵਰਗੀ ਲੱਗਦੀ ਹੈ।", "సంరక్షణ అనేది కుటుంబంలా అనిపించే చోట."],
  createAccount: ["Create account", "கணக்கை உருவாக்கு", "खाता बनाएँ", "അക്കൗണ്ട് സൃഷ്ടിക്കുക", "অ্যাকাউন্ট তৈরি করুন", "ખાતું બનાવો", "ಖಾತೆ ರಚಿಸಿ", "खाते तयार करा", "ଖାତା ତିଆରି କରନ୍ତୁ", "ਖਾਤਾ ਬਣਾਓ", "ఖాతా సృష్టించండి"],
  signedIn: ["Signed in.", "உள்நுழைந்தீர்கள்.", "साइन इन हो गया।", "സൈൻ ഇൻ ചെയ്തു.", "সাইন ইন হয়েছে।", "સાઇન ઇન થયું.", "ಸೈನ್ ಇನ್ ಆಗಿದೆ.", "साइन इन झाले.", "ସାଇନ୍ ଇନ୍ ହେଲା।", "ਸਾਈਨ ਇਨ ਹੋ ਗਿਆ।", "సైన్ ఇన్ అయింది."],
  accountCreated: ["Account created.", "கணக்கு உருவாக்கப்பட்டது.", "खाता बन गया।", "അക്കൗണ്ട് സൃഷ്ടിച്ചു.", "অ্যাকাউন্ট তৈরি হয়েছে।", "ખાતું બન્યું.", "ಖಾತೆ ರಚಿಸಲಾಗಿದೆ.", "खाते तयार झाले.", "ଖାତା ତିଆରି ହେଲା।", "ਖਾਤਾ ਬਣ ਗਿਆ।", "ఖాతా సృష్టించబడింది."],
  parentEntry: ["Parents", "பெற்றோர்", "माता-पिता", "മാതാപിതാക്കൾ", "অভিভাবক", "માતા-પિતા", "ಪೋಷಕರು", "पालक", "ପିତାମାତା", "ਮਾਪੇ", "తల్లిదండ్రులు"],
  ammaEntry: ["Grandparent", "தாத்தா/பாட்டி", "दादा/दादी", "മുത്തച്ഛൻ/മുത്തശ്ശി", "দাদু/দিদা", "દાદા/દાદી", "ಅಜ್ಜ/ಅಜ್ಜಿ", "आजोबा/आजी", "ଜେଜେବାପା/ଜେଜେମା", "ਦਾਦਾ/ਦਾਦੀ", "తాత/అమ్మమ్మ"],
  kidEntry: ["Kids", "குழந்தைகள்", "बच्चे", "കുട്ടികൾ", "শিশুরা", "બાળકો", "ಮಕ್ಕಳು", "मुले", "ପିଲାମାନେ", "ਬੱਚੇ", "పిల్లలు"],
};
const LANG = storedLanguage("familyLang");
const T = localize(WORDS, LANG);

const FEATURES = [
  { icon: "✨", key: "overview", href: "/family" },
  { icon: "📅", key: "today", href: "/family/today" },
  { icon: "📞", key: "calls", href: "/family/calls" },
  { icon: "⏰", key: "reminders", href: "/family/reminders" },
  { icon: "🩺", key: "medical", href: "/family/medical" },
  { icon: "🧾", key: "bills", href: "/family/bills" },
  { icon: "💰", key: "expenses", href: "/family/expenses" },
  { icon: "🛒", key: "orders", href: "/family/orders" },
  { icon: "👪", key: "family", href: "/family/family" },
  { icon: "🔐", key: "users", href: "/family/users" },
  { icon: "🔗", key: "apps", href: "/family/applinks" },
  { icon: "🎙️", key: "voice", href: "/family/family" },
];

const tile = (t) => html`<a class="tile" href="${t.href}"><span class="stamp" aria-hidden="true">${t.icon}</span><span class="tile-label">${T[t.key]}</span></a>`;

function paint(elderHref) {
  $("#features").innerHTML = join(FEATURES.map(tile)).__html;
  $("#elder-link").href = elderHref;
}

async function current() {
  const familyId = Number(localStorage.getItem("familyId"));
  if (!familyId) return null;
  try {
    return await api(`/v1/families/${familyId}/dashboard`);
  } catch (_) {
    localStorage.removeItem("familyId");
    return null;
  }
}

async function startDemo(button) {
  button.classList.add("busy");
  try {
    const clock = await api("/v1/clock").catch(() => null);
    const day = istDate(clock?.now_ist ?? new Date().toISOString());
    await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } }).catch(() => null);
    const res = await api("/v1/demo/seed", { method: "POST" });
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" }).catch(() => null);
    await boot();
  } catch (err) {
    toast(err.message);
  } finally {
    button.classList.remove("busy");
  }
}

const ROLE_KEY = "raagRole";
const elderHref = () => {
  const token = localStorage.getItem("elderToken");
  return token ? `/link/${token}` : "/elder";
};
const freshLaunch = () => !document.referrer || new URL(document.referrer).origin !== location.origin;

function showGate(open) {
  $("#role-gate").hidden = !open;
  document.body.classList.toggle("gated", open);
}

function chooseRole(role) {
  localStorage.setItem(ROLE_KEY, role);
  if (role === "user") return location.assign(elderHref());
  showGate(false);
  tour("home", HOME_TOUR, { lang: LANG, names: tourNames() });
}

function inviteFromUrl() {
  return new URLSearchParams(location.search).get("invite")?.trim() || "";
}

let authMode = inviteFromUrl() ? "register" : "login";

function renderHomeAuth(user) {
  const box = $("#home-auth");
  const courtyard = $(".courtyard");
  if (!box) return;
  if (user) {
    box.hidden = true;
    box.innerHTML = "";
    if (courtyard) courtyard.hidden = false;
    return;
  }
  const prefill = inviteFromUrl();
  if (courtyard) courtyard.hidden = true;
  box.hidden = false;
  box.innerHTML = html`
    <nav class="home-who">
      <a class="home-who-btn" href="/login/amma"><span aria-hidden="true">👵</span>${T.ammaEntry}</a>
      <a class="home-who-btn" href="/login/kid"><span aria-hidden="true">🧒</span>${T.kidEntry}</a>
    </nav>
    <div class="home-auth-card">
      <h2 class="home-auth-title">${T.parentEntry}</h2>
      <div class="home-auth-tabs">
        <button type="button" class="btn sm ${authMode === "login" ? "primary" : ""}" data-auth-mode="login">${T.signIn}</button>
        <button type="button" class="btn sm ${authMode === "register" ? "primary" : ""}" data-auth-mode="register">${T.createAccount}</button>
      </div>
      ${authMode === "login"
        ? html`
          <form class="home-auth-form" data-home-auth="login">
            <label class="field">Email<input name="email" type="email" placeholder="priya@example.com" required></label>
            <label class="field">Password<input name="password" type="password" placeholder="••••••••" required></label>
            <div class="home-auth-actions"><button class="btn primary">${T.signIn}</button></div>
          </form>`
        : html`
          <form class="home-auth-form" data-home-auth="register">
            <label class="field">Name<input name="name" placeholder="Priya" required maxlength="120"></label>
            <label class="field">Email<input name="email" type="email" placeholder="priya@example.com" required></label>
            <label class="field">Password (8+ chars)<input name="password" type="password" minlength="8" placeholder="At least 8 characters" required></label>
            <label class="field">Language<select name="language">${raw(pickerOptions(LANG))}</select></label>
            <label class="field">Invite token (optional)<input name="invite_code" value="${prefill}" placeholder="Leave blank to create family"></label>
            <div class="home-auth-actions"><button class="btn primary">${T.createAccount}</button></div>
          </form>`}
    </div>`.__html;
}

async function submitHomeAuth(form) {
  const kind = form.dataset.homeAuth;
  const f = new FormData(form);
  const btn = form.querySelector("button[type=submit], .btn.primary");
  btn?.classList.add("busy");
  try {
    const familyId = Number(localStorage.getItem("familyId")) || null;
    const res = kind === "login"
      ? await api("/v1/auth/login", { method: "POST", body: { email: f.get("email"), password: f.get("password") } })
      : await api("/v1/auth/register", {
          method: "POST",
          body: {
            name: f.get("name"),
            email: f.get("email"),
            password: f.get("password"),
            language: f.get("language"),
            claim_family_id: familyId,
            invite_code: String(f.get("invite_code") || "").trim() || null,
          },
        });
    localStorage.setItem(AUTH_TOKEN_KEY, res.token);
    localStorage.setItem(ROLE_KEY, "admin");
    const fams = res.user?.families ?? [];
    const active = fams.find((x) => x.family_id === familyId) ?? fams[0] ?? null;
    if (active?.family_id) {
      localStorage.setItem("familyId", String(active.family_id));
    }
    toast(kind === "login" ? T.signedIn : T.accountCreated);
    location.assign(active?.elder_link ?? "/family");
  } catch (err) {
    toast(err.message);
  } finally {
    btn?.classList.remove("busy");
  }
}

async function showAccount() {
  const user = localStorage.getItem(AUTH_TOKEN_KEY) ? (await api("/v1/auth/me").catch(() => null))?.user : null;
  if (!user) localStorage.removeItem(AUTH_TOKEN_KEY);
  $("#account").textContent = user ? `👤 ${user.name}` : `🔐 ${T.signIn}`;
  $("#signout").hidden = !user;
  const topUser = $("#top-user");
  if (topUser) {
    topUser.hidden = !user;
    if (user) $("#top-username").textContent = `👤 ${user.name}`;
  }
  renderHomeAuth(user);
}

async function signOut() {
  await api("/v1/auth/logout", { method: "POST" }).catch(() => null);
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem("familyId");
  localStorage.removeItem("elderToken");
  toast(T.signedOut);
  showAccount();
  boot();
}

async function boot() {
  const [dash, demoClock] = await Promise.all([current(), api("/v1/clock").catch(() => null)]);
  $("#start-demo").hidden = !demoClock;
  const elder = dash?.members?.find((m) => m.role === "elder" && m.link_token);
  if (elder) localStorage.setItem("elderToken", elder.link_token);
  const token = elder?.link_token ?? localStorage.getItem("elderToken");
  paint(token ? `/link/${token}` : "/elder");
  const pill = $("#family-pill");
  pill.hidden = !dash;
  if (dash) pill.textContent = dash.members.filter((m) => m.role !== "child").map((m) => m.form_of_address || m.name).join(" · ");
  $("#start-demo").textContent = dash ? T.reset : T.start;
  const name = elder ? elder.form_of_address || elder.name : localStorage.getItem("elderName");
  if (name) {
    localStorage.setItem("elderName", name);
    $("#elder-label").textContent = T.screenOf.replace("{name}", name);
    $("#role-elder").textContent = `${name} · ${localName(LANG, name)}`;
  }
  setThemeDefaults(dash?.settings?.themes);
  applyTheme("family");
  fillPicker($("#theme"), "family", LANG);
}

function chooseLanguage(lang) {
  if (lang === LANG) return;
  localStorage.setItem("familyLang", lang);
  location.reload();
}

function paintStatic() {
  document.documentElement.lang = LANG.slice(0, 2);
  for (const id of ["#home-lang", "#gate-lang"]) {
    $(id).innerHTML = pickerOptions(LANG);
    $(id).setAttribute("aria-label", strings(LANG).language ?? "Language");
    $(id).addEventListener("change", (ev) => chooseLanguage(ev.target.value));
  }
  const menu = $(".menu-btn");
  menu.setAttribute("aria-label", strings(LANG).menu);
  menu.title = strings(LANG).menu;
  $("#elder-label").textContent = T.herScreen;
  $("#switch-role").textContent = T.switch;
  $("#theme").setAttribute("aria-label", T.theme);
  $("#signout").textContent = T.signOut;
  if ($("#top-signout")) $("#top-signout").textContent = T.signOut;
  $(".tagline").textContent = T.tagline;
  $("#start-demo").textContent = T.start;
  $("#role-title").textContent = T.who;
  $("[data-role=admin] span:last-child").textContent = T.admin;
  $("#role-elder").textContent = T.grand;
  $(".home-logo img").alt = brandName(LANG);
  $("#features").setAttribute("aria-label", brandName(LANG));
}

const tourNames = () => ({ elder: localStorage.getItem("elderName") ?? "" });

$("#start-demo").addEventListener("click", (ev) => startDemo(ev.currentTarget));
$("#signout").addEventListener("click", signOut);
$("#top-signout")?.addEventListener("click", signOut);
$("#home-auth")?.addEventListener("click", (ev) => {
  const btn = ev.target.closest("[data-auth-mode]");
  if (!btn) return;
  authMode = btn.dataset.authMode;
  renderHomeAuth(null);
});
$("#home-auth")?.addEventListener("submit", (ev) => {
  const form = ev.target.closest("form[data-home-auth]");
  if (!form) return;
  ev.preventDefault();
  submitHomeAuth(form);
});
paintStatic();
wireMenus();
applyTheme("family");
fillPicker($("#theme"), "family", LANG);
$("#theme").addEventListener("change", (ev) => chooseTheme("family", ev.target.value));
showAccount();
$("#switch-role").addEventListener("click", () => showGate(true));
$("#role-gate").addEventListener("click", (ev) => {
  const choice = ev.target.closest("[data-role]");
  if (choice) chooseRole(choice.dataset.role);
});

const paired = localStorage.getItem("raag.paired");
if (paired && !localStorage.getItem(AUTH_TOKEN_KEY) && /^\/(link|kid)\//.test(paired)) location.replace(paired);
showGate(false);
$("#menu-help").append(helpButton(LANG, () => tour("home", HOME_TOUR, { lang: LANG, force: true, names: tourNames() })));
boot();
