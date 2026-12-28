import { $, AUTH_TOKEN_KEY, api, esc, html, istDate, join, raw, toast, wireMenus } from "./lib.js";
import { HELLO, floatingSneham } from "./sneham.js";
import { askPhrase, localMessage, localName, localRelation, strings } from "./i18n.js";
import { brandName, dateText, pick, pickerOptions, storedLanguage } from "./languages.js";
import { setVoiceToken, speak as talk, voiceState } from "./talk.js";
import { mountHandsFree, repaintHandsFree, tryCommand } from "./elder-handsfree.js";
import { playTracks } from "./elder-music.js";
import { REPLY_ROLES, mountVoiceNotes, playVoice, replyTo } from "./elder-voice.js";
import { mountHelp } from "./elder-help.js";
import { helpButton, retellTour, tour } from "./tour.js";
import { ELDER_TOUR } from "./tours.js";
import { applyTheme, setThemeDefaults } from "./themes.js";
import { watchCalls } from "./ring.js";
import { watchPlay } from "./elder-play.js";

wireMenus();

const LANG_KEY = "elderLang";
const MIC_BLOCKED = ["The mic needs a secure https link. Please type instead.", "மைக் வேலை செய்ய https இணைப்பு தேவை. தயவுசெய்து தட்டச்சு செய்யுங்கள்.", "माइक के लिए https लिंक चाहिए। कृपया लिखकर भेजें।", "മൈക്കിന് https ലിങ്ക് വേണം. ദയവായി ടൈപ്പ് ചെയ്യുക.", "মাইকের একটি সুরক্ষিত https লিঙ্ক প্রয়োজন। অনুগ্রহ করে টাইপ করুন।", "માઇકને સુરક્ષિત https લિંકની જરૂર છે. કૃપા કરીને તેના બદલે ટાઇપ કરો.", "ಮೈಕ್‌ಗೆ ಸುರಕ್ಷಿತ https ಲಿಂಕ್ ಅಗತ್ಯವಿದೆ. ದಯವಿಟ್ಟು ಬದಲಿಗೆ ಟೈಪ್ ಮಾಡಿ.", "माइकला सुरक्षित https लिंकची आवश्यकता आहे. कृपया त्याऐवजी टाइप करा.", "ମାଇକ୍କୁ ଏକ ସୁରକ୍ଷିତ https ଲିଙ୍କ୍ ଦରକାର। ଦୟାକରି ଏହା ବଦଳରେ ଟାଇପ୍ କରନ୍ତୁ।", "ਮਾਈਕ ਨੂੰ ਇੱਕ ਸੁਰੱਖਿਅਤ https ਲਿੰਕ ਦੀ ਲੋੜ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਇਸ ਦੀ ਬਜਾਏ ਟਾਈਪ ਕਰੋ।", "మైక్‌కు సురక్షితమైన https లింక్ అవసరం. దయచేసి బదులుగా టైప్ చేయండి."];
const COLORS = [
  "linear-gradient(135deg,#f3c95b,#c9891a)",
  "linear-gradient(135deg,#7fc8a9,#2f8a63)",
  "linear-gradient(135deg,#8fb3f0,#3d68b8)",
  "linear-gradient(135deg,#f0a58f,#c25a3a)",
  "linear-gradient(135deg,#c3a3ef,#7a4bb3)",
];
const state = { token: null, data: null, authUser: null, postcards: [], lang: storedLanguage(LANG_KEY), t: null };
state.t = strings(state.lang);

function tokenFromPage() {
  const fromPath = location.pathname.startsWith("/link/") ? location.pathname.split("/").pop() : null;
  const fromQuery = new URLSearchParams(location.search).get("t");
  const token = fromPath || fromQuery || localStorage.getItem("elderToken");
  if (token) localStorage.setItem("elderToken", token);
  return token;
}

async function recoverTokenFromActiveFamily() {
  const familyId = Number(localStorage.getItem("familyId"));
  if (!familyId) return null;
  try {
    const dash = await api(`/v1/families/${familyId}/dashboard`);
    const elder = dash.members?.find((m) => m.role === "elder" && m.link_token);
    if (elder?.link_token) {
      localStorage.setItem("elderToken", elder.link_token);
      return elder.link_token;
    }
  } catch (_) {}
  return null;
}

const speak = (text, lang = state.lang) => talk(text, lang);

function bubble(who, content) {
  const el = document.createElement("div");
  el.className = `bubble ${who}`;
  el.innerHTML = content.__html ?? esc(content);
  $("#chat").append(el);
  requestAnimationFrame(() => el.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  return el;
}

function callBubble(contact, tel, el) {
  const { t, lang } = state;
  const dName = localName(lang, contact.name);
  const content = html`<div class="call-status">${t.calling} <strong>${dName}</strong>…</div><a class="call-now" href="${tel}">📞 ${dName} · ${t.call}</a>`;
  if (el) el.innerHTML = content.__html;
  else bubble("helper", content);
  speak(`${t.calling} ${dName}`);
  if (matchMedia("(pointer: coarse)").matches) location.href = tel;
}

async function callContact(contact) {
  if (!contact) return;
  const dName = localName(state.lang, contact.name);
  bubble("me", dName);
  const pending = bubble("helper", html`<span class="typing"><i></i><i></i><i></i></span>`);
  const res = await api(`/v1/link/${state.token}/call`, { method: "POST", body: { member_id: contact.id } }).catch(() => null);
  callBubble(contact, res?.tel ?? `tel:${contact.phone}`, pending);
}

const STEP_BACK = ["Back", "முந்தைய", "पिछला", "മുമ്പത്തെ", "আগের", "પાછલું", "ಹಿಂದಿನ", "मागील", "ପୂର୍ବ", "ਪਿਛਲਾ", "మునుపటి"];
const STEP_NEXT = ["Next", "அடுத்தது", "अगला", "അടുത്തത്", "পরেরটি", "આગળનું", "ಮುಂದಿನದು", "पुढचे", "ପରବର୍ତ୍ତୀ", "ਅਗਲਾ", "తదుపరిది"];

function stepButtons(steps) {
  const back = pick(STEP_BACK, state.lang);
  const next = pick(STEP_NEXT, state.lang);
  return html`<span class="step-row">${steps.at > 1 ? html`<button type="button" class="step-btn" data-say="${back}">◀ ${back}</button>` : ""}<button type="button" class="step-btn" data-say="${next}">${next} ▶</button></span>`;
}

function musicBubble(res, pending) {
  const tracks = res.music.tracks ?? [];
  pending.innerHTML = html`${res.reply}${tracks.length ? "" : html`<a class="call-now joy-link" href="${res.music.search_url}" target="_blank" rel="noopener">▶ YouTube</a>`}`.__html;
  const said = speak(res.reply, res.language);
  if (tracks.length) said.then(() => playTracks(tracks));
}

async function ask(text) {
  if (!text.trim()) return;
  if (tryCommand(text)) return;
  bubble("me", text);
  const pending = bubble("helper", html`<span class="typing"><i></i><i></i><i></i></span>`);
  try {
    const res = await api(`/v1/link/${state.token}/chat`, { method: "POST", body: { text, language: state.lang } });
    const contact = res.action?.call && state.data.contacts.find((c) => c.id === res.action.call);
    if (contact) {
      callBubble(contact, res.action.tel ?? `tel:${contact.phone}`, pending);
    } else if (res.music) {
      musicBubble(res, pending);
    } else if (res.joy || res.link) {
      const link = res.link && (!res.link.url.startsWith("#") || document.getElementById(res.link.url.slice(1))?.hidden === false) ? res.link : null;
      pending.innerHTML = html`${res.reply}${link ? html`<a class="call-now joy-link" href="${link.url}" ${/^[/#]/.test(link.url) ? "" : raw('target="_blank" rel="noopener"')}>▶ ${link.label}</a>` : ""}${res.steps ? stepButtons(res.steps) : ""}`.__html;
      speak(res.reply, res.language);
    } else if (res.reply && !res.choices) {
      pending.textContent = res.reply;
      speak(res.reply, res.language);
    } else {
      pending.textContent = state.t.notSure;
      speak(state.t.notSure);
    }
  } catch (_) {
    pending.textContent = state.t.sayAgain;
  }
}

function renderContacts() {
  const contacts = state.data?.contacts ?? [];
  $("#contacts").innerHTML = contacts.length ? join(
    contacts.map((c, i) => {
      const dName = localName(state.lang, c.name);
      const rel = localRelation(state.lang, c.relation);
      return html`
        <button class="contact" type="button" data-id="${c.id}" aria-label="${state.t.call} ${dName}" style="--i:${i}">
          ${c.photo_url ? html`<img class="avatar" src="${c.photo_url}" alt="">` : html`<span class="avatar" style="background:${COLORS[i % COLORS.length]}">${dName.slice(0, 1)}</span>`}
          <span class="contact-info">
            <strong class="contact-name">${dName}</strong>
            ${rel ? html`<span class="contact-rel">${rel}</span>` : ""}
          </span>
          <span class="call-pill">📞 ${state.t.tapToCall}</span>
        </button>`;
    }),
  ) : html`<p class="muted">${state.t.noContacts}</p>`.__html;

  const quick = $("#quick-asks");
  if (quick) {
    quick.innerHTML = join(
      contacts.map((c) => {
        const dName = localName(state.lang, c.name);
        const phrase = askPhrase(state.lang, dName);
        return html`<button type="button" class="quick-chip" data-say="${phrase}">💬 “${phrase}”</button>`;
      }),
    );
  }
}

function greetingItems() {
  return (state.data?.greetings ?? []).flatMap((day) =>
    day.greetings.map((g) => ({ mark: "🎉", from: localName(state.lang, g.from), text: localMessage(state.lang, g.text) })),
  );
}

function messageItems() {
  return [
    ...greetingItems(),
    ...state.postcards.map((p) => ({
      mark: p.kind === "milestone" ? "🌟" : p.kind === "health" ? "🩺" : p.kind === "video" ? "📹" : "",
      from: localName(state.lang, p.from),
      text: (p.audio_seconds && p.original_text === "🎤" ? `🎙️ ${p.audio_seconds}s` : localMessage(state.lang, p.text || p.original_text)),
      voice: p.audio_seconds ? p.id : null,
      replyTo: p.from_member_id,
      heard: Boolean(p.audio_seconds && p.original_text && p.original_text !== "🎤"),
    })),
    ...(state.data?.messages ?? []).map((m) => ({
      from: localName(state.lang, m.from),
      text: localMessage(state.lang, m.text),
    })),
  ];
}

function renderMessages() {
  const items = messageItems();
  const box = $("#messages");
  box.hidden = !items.length;
  $("#messages-heading").textContent = greetingItems().length ? `🎉 ${pick(GREETINGS_TODAY, state.lang)}` : `💌 ${state.t.messages}`;
  $("#messages-list").innerHTML = join(
    items.map(
      (m, i) => html`
        <div class="message">
          <div class="text">
            <div class="from">${m.mark ? html`<span aria-hidden="true">${m.mark}</span> ` : ""}${m.from}</div>
            <div class="msg-body">${m.text}</div>
          </div>
          <button type="button" class="play-btn" data-play="${i}" aria-label="${state.t.play}">
            <span aria-hidden="true">${m.voice ? "▶️" : "🔊"}</span> <span>${state.t.play}</span>
          </button>
          ${m.replyTo && canReply(m.replyTo) ? html`<button type="button" class="play-btn reply-btn" data-reply="${m.replyTo}"><span aria-hidden="true">↩️</span> <span>${pick(REPLY, state.lang)}</span></button>` : ""}
          ${m.heard ? html`<button type="button" class="play-btn" data-say-text="${i}"><span aria-hidden="true">🔊</span> <span>${pick(IN_MY_LANGUAGE, state.lang)}</span></button>` : ""}
        </div>`,
    ),
  );
  mountVoiceNotes(state.token, state.data, state.lang);
}

let sneham = null;

function mountSneham() {
  sneham ??= floatingSneham(() => {
    document.querySelector('.book-tab[data-page="assistant-card"]')?.click();
    $("#say")?.focus();
  });
  const message = (HELLO[state.lang] ?? HELLO["en-IN"]).replace("{assistant}", state.data?.assistant ?? "Sneham");
  sneham.say(message);
  sneham.close(state.t.close);
  return sneham;
}

const GREETINGS_TODAY = ["Greetings for you today", "இன்று உங்களுக்கான வாழ்த்துகள்", "आज आपके लिए शुभकामनाएँ", "ഇന്ന് നിങ്ങൾക്കുള്ള ആശംസകൾ", "আজ আপনার জন্য শুভেচ্ছা", "આજે તમારા માટે શુભેચ્છાઓ", "ಇಂದು ನಿಮಗಾಗಿ ಶುಭಾಶಯಗಳು", "आज तुमच्यासाठी शुभेच्छा", "ଆଜି ଆପଣଙ୍କ ପାଇଁ ଶୁଭେଚ୍ଛା", "ਅੱਜ ਤੁਹਾਡੇ ਲਈ ਵਧਾਈਆਂ", "ఈ రోజు మీ కోసం శుభాకాంక్షలు"];
const IN_MY_LANGUAGE = ["In my language", "என் மொழியில்", "मेरी भाषा में", "എന്റെ ഭാഷയിൽ", "আমার ভাষায়", "મારી ભાષામાં", "ನನ್ನ ಭಾಷೆಯಲ್ಲಿ", "माझ्या भाषेत", "ମୋ ଭାଷାରେ", "ਮੇਰੀ ਭਾਸ਼ਾ ਵਿੱਚ", "నా భాషలో"];
const REPLY = ["Reply", "பதில் சொல்", "जवाब दें", "മറുപടി", "উত্তর দিন", "જવાબ આપો", "ಉತ್ತರಿಸಿ", "उत्तर द्या", "ଉତ୍ତର ଦିଅନ୍ତୁ", "ਜਵਾਬ ਦਿਓ", "జవాబు ఇవ్వండి"];
const canReply = (id) => (state.data?.contacts ?? []).some((c) => c.id === id && REPLY_ROLES.includes(c.role));
const GAMES_LABEL = ["Games", "விளையாட்டு", "खेल", "കളികൾ", "গেমস", "રમતો", "ಆಟಗಳು", "खेळ", "ଖେଳଗୁଡ଼ିକ", "ਖੇਡਾਂ", "ఆటలు"];
const SIGN_OUT = ["Sign out", "வெளியேறு", "साइन आउट", "പുറത്തിറങ്ങുക", "সাইন আউট", "સાઇન આઉટ", "ಸೈನ್ ಔಟ್", "साइन आउट", "ସାଇନ୍ ଆଉଟ୍", "ਸਾਈਨ ਆਊਟ", "సైన్ అవుట్"];

function renderTopUser() {
  const box = $("#top-user");
  if (!box) return;
  const name = state.authUser?.name || state.data?.name || "";
  box.hidden = !name;
  if (name) $("#top-username").textContent = `👤 ${name}`;
  const btn = $("#top-signout");
  if (btn) btn.textContent = pick(SIGN_OUT, state.lang);
}

async function loadAuthUser() {
  if (!localStorage.getItem(AUTH_TOKEN_KEY)) return;
  const res = await api("/v1/auth/me").catch(() => null);
  state.authUser = res?.user ?? null;
  if (!state.authUser) localStorage.removeItem(AUTH_TOKEN_KEY);
  renderTopUser();
}

async function signOut() {
  if (localStorage.getItem(AUTH_TOKEN_KEY)) {
    await api("/v1/auth/logout", { method: "POST" }).catch(() => null);
  }
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem("familyId");
  localStorage.removeItem("elderToken");
  localStorage.removeItem("raag.device");
  location.assign("/");
}

const tourNames = () => ({ assistant: state.data?.assistant ?? "", elder: state.data ? localName(state.lang, state.data.name) : "" });

function renderChrome() {
  const { t, lang } = state;
  document.documentElement.lang = lang.slice(0, 2);
  $("#games-label").textContent = pick(GAMES_LABEL, lang);
  for (const menu of document.querySelectorAll(".menu-btn")) {
    menu.setAttribute("aria-label", t.menu);
    menu.title = t.menu;
  }
  $("#foot-family").textContent = t.familyHub;
  $("#games-link").href = state.token ? `/games?t=${state.token}` : "/games";
  $("#back-raag").textContent = `← ${brandName(lang)}`;
  $("#foot-raag").textContent = brandName(lang);
  document.title = document.title.replace(/^[^·]+·/, `${brandName(lang)} ·`);
  $(".elder-top-bar .tour-help")?.remove();
  $("#games-link").after(helpButton(lang, () => tour("elder", ELDER_TOUR, { lang: state.lang, force: true, names: tourNames() })));
  if (sneham) mountSneham();
  const elderName = state.data ? localName(lang, state.data.name) : "";
  if (elderName) document.title = `${brandName(lang)} · ${elderName}`;
  $("#hello").textContent = elderName ? `${t.hello}, ${elderName}` : t.hello;
  $("#when").textContent = dateText(new Date(), lang, true);
  $("#family-heading").textContent = `📞 ${t.familyHeading}`;
  $("#voice-heading").textContent = `🎤 ${t.voiceHeading}`;
  $("#say").placeholder = t.placeholder;
  $("#say").setAttribute("aria-label", t.placeholder);
  $("#mic").setAttribute("aria-label", t.speak);
  $("#send").setAttribute("aria-label", t.send);
  $("#lang-label").textContent = t.language;
  $("#lang").innerHTML = pickerOptions(lang);
  $("#no-link-text").textContent = t.noLink;
  $("#elder-seed").textContent = `✨ ${t.startDemo}`;
  $("#go-family-btn").textContent = `${t.openFamily} →`;
  repaintHandsFree();
  renderTopUser();
}

function setConnectedState(connected) {
  $("#contacts-card").hidden = !connected;
  $("#assistant-card").hidden = !connected;
  $("#no-link-card").hidden = connected;
  if (!connected) $("#messages").hidden = true;
}

function setLanguage(lang) {
  state.lang = lang;
  state.t = strings(lang);
  localStorage.setItem(LANG_KEY, lang);
  renderChrome();
  retellTour(lang);
  if (!state.data) return;
  renderContacts();
  renderMessages();
  $("#chat").innerHTML = "";
  bubble("helper", state.t.ask);
  speak(state.t.ask);
}

function setupVoice() {
  if (window.RaagNative) return;
  mountHandsFree({
    ask,
    lang: () => state.lang,
    assistant: () => state.data?.assistant ?? "Sneham",
    blocked: () => pick(MIC_BLOCKED, state.lang),
  });
}

function noLink() {
  if (localStorage.getItem("raag.device")?.startsWith("/link/")) {
    localStorage.removeItem("raag.device");
    return location.replace("/");
  }
  setConnectedState(false);
}

async function load() {
  renderChrome();
  state.token = tokenFromPage() || (await recoverTokenFromActiveFamily());
  if (!state.token) return noLink();
  try {
    state.data = await api(`/v1/link/${state.token}`);
  } catch (_) {
    localStorage.removeItem("elderToken");
    state.token = await recoverTokenFromActiveFamily();
    if (!state.token) return noLink();
    try {
      state.data = await api(`/v1/link/${state.token}`);
    } catch (__) {
      return noLink();
    }
  }
  setConnectedState(true);
  setVoiceToken(state.token);
  watchCalls(state.token, () => state.lang);
  watchPlay(state.token, () => state.lang);
  mountHelp(state.token, () => state.lang);
  localStorage.setItem("elderName", state.data.name);
  setThemeDefaults(state.data.themes);
  applyTheme("elder");
  document.dispatchEvent(new Event("raag:theme"));
  if (!localStorage.getItem(LANG_KEY)) {
    state.lang = storedLanguage(LANG_KEY, state.data.language);
    state.t = strings(state.lang);
  }
  renderChrome();
  renderContacts();
  $("#chat").innerHTML = "";
  bubble("helper", state.t.ask);
  const postcards = await api(`/v1/link/${state.token}/postcards`).catch(() => []);
  state.postcards = Array.isArray(postcards) ? postcards : postcards.postcards ?? [];
  renderMessages();
  tour("elder", ELDER_TOUR, { lang: state.lang, names: tourNames() });
  greetHer();
}

async function greetHer() {
  const hi = mountSneham();
  const g = await api(`/v1/link/${state.token}/greet`, { method: "POST", body: { language: state.lang } }).catch(() => null);
  if (g?.greeting) hi.say(g.greeting);
  hi.greet();
  if (!g?.reply) return remindDue();
  bubble("helper", g.reply);
  speak(g.reply, g.language);
  if (g.messages?.length) {
    const cards = await api(`/v1/link/${state.token}/postcards`).catch(() => null);
    if (Array.isArray(cards)) {
      state.postcards = cards;
      renderMessages();
    }
  }
}

const LIVE_MS = 30 * 1000;
let lastSeen = "";

const TOLD_KEY = "raag.told";
const told = () => new Set(JSON.parse(localStorage.getItem(TOLD_KEY) || "[]"));

async function remindDue() {
  if (document.hidden || !state.token || voiceState() !== "quiet") return;
  const due = await api(`/v1/link/${state.token}/due`).catch(() => []);
  const seen = told();
  const next = (Array.isArray(due) ? due : []).find((d) => !seen.has(d.event_id));
  if (!next) return;
  seen.add(next.event_id);
  localStorage.setItem(TOLD_KEY, JSON.stringify([...seen].slice(-60)));
  const res = await api(`/v1/link/${state.token}/due/${next.event_id}/say`, { method: "POST", body: { language: state.lang } }).catch(() => null);
  if (!res?.text) return;
  bubble("helper", `⏰ ${res.text}`);
  speak(res.text, res.language);
}

async function refreshQuietly() {
  if (document.hidden || !state.token) return;
  remindDue();
  const [data, postcards] = await Promise.all([api(`/v1/link/${state.token}`).catch(() => null), api(`/v1/link/${state.token}/postcards`).catch(() => null)]);
  if (!data) return;
  const cards = Array.isArray(postcards) ? postcards : postcards?.postcards ?? state.postcards;
  const seen = JSON.stringify([data, cards]);
  if (seen === lastSeen) return;
  lastSeen = seen;
  const known = new Set(state.postcards.map((p) => p.id));
  const fresh = cards.filter((p) => p.kind === "video" && !known.has(p.id));
  state.data = data;
  state.postcards = cards;
  fresh.forEach((p) => {
    const text = localMessage(state.lang, p.text || p.original_text);
    bubble("helper", `📹 ${text}`);
    speak(text);
  });
  renderContacts();
  renderMessages();
}

setInterval(refreshQuietly, LIVE_MS);
document.addEventListener("visibilitychange", refreshQuietly);

$("#elder-seed")?.addEventListener("click", async (ev) => {
  const btn = ev.currentTarget;
  btn.classList.add("busy");
  try {
    const clock = await api("/v1/clock").catch(() => null);
    const day = istDate(clock?.now_ist ?? new Date().toISOString());
    await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } }).catch(() => null);
    const res = await api("/v1/demo/seed", { method: "POST" });
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" }).catch(() => null);
    const dash = await api(`/v1/families/${res.id}/dashboard`);
    const elder = dash.members?.find((m) => m.role === "elder" && m.link_token);
    if (elder?.link_token) {
      localStorage.setItem("elderToken", elder.link_token);
      history.replaceState(null, "", `/link/${elder.link_token}`);
    }
    await load();
  } catch (err) {
    toast(err.message);
  } finally {
    btn.classList.remove("busy");
  }
});

$("#contacts").addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-id]");
  if (b) callContact(state.data.contacts.find((c) => c.id === Number(b.dataset.id)));
});

for (const box of [$("#quick-asks"), $("#chat")]) {
  box?.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-say]");
    if (b) ask(b.dataset.say);
  });
}

$("#messages").addEventListener("click", (ev) => {
  const reply = ev.target.closest("[data-reply]");
  if (reply) return replyTo(Number(reply.dataset.reply));
  const said = ev.target.closest("[data-say-text]");
  if (said) return speak(messageItems()[Number(said.dataset.sayText)].text, state.lang);
  const b = ev.target.closest("[data-play]");
  if (!b) return;
  const m = messageItems()[Number(b.dataset.play)];
  if (m.voice) playVoice(state.token, m.voice);
  else speak(`${m.from}: ${m.text}`);
});

$("#lang").addEventListener("change", (ev) => setLanguage(ev.target.value));

$("#composer").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const input = $("#say");
  ask(input.value);
  input.value = "";
});

$("#top-signout")?.addEventListener("click", signOut);
setupVoice();
loadAuthUser();
load();
