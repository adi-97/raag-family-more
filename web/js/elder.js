import { $, api, esc, html, istDate, join, raw, toast } from "./lib.js";
import { askPhrase, localMessage, localName, localRelation, strings } from "./i18n.js";
import { brandName, pickerOptions, speechCode, storedLanguage } from "./languages.js";
import { canHear, hear, setVoiceToken, speak as talk } from "./talk.js";
import { mountVoiceNotes, playVoice } from "./elder-voice.js";
import { helpButton, tour } from "./tour.js";
import { ELDER_TOUR } from "./tours.js";

const LANG_KEY = "elderLang";
const MIC_BLOCKED = {
  "en-IN": "The mic needs a secure https link. Please type instead.",
  "ta-IN": "மைக் வேலை செய்ய https இணைப்பு தேவை. தயவுசெய்து தட்டச்சு செய்யுங்கள்.",
  "hi-IN": "माइक के लिए https लिंक चाहिए। कृपया लिखकर भेजें।",
  "ml-IN": "മൈക്കിന് https ലിങ്ക് വേണം. ദയവായി ടൈപ്പ് ചെയ്യുക.",
};
const COLORS = [
  "linear-gradient(135deg,#f3c95b,#c9891a)",
  "linear-gradient(135deg,#7fc8a9,#2f8a63)",
  "linear-gradient(135deg,#8fb3f0,#3d68b8)",
  "linear-gradient(135deg,#f0a58f,#c25a3a)",
  "linear-gradient(135deg,#c3a3ef,#7a4bb3)",
];
const state = { token: null, data: null, postcards: [], lang: storedLanguage(LANG_KEY), t: null };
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

const speak = (text) => talk(text, state.lang);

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

function matchLocalContact(text) {
  const norm = text.trim().toLowerCase();
  if (!norm || !state.data?.contacts) return null;
  return state.data.contacts.find((c) => {
    const rawName = c.name.toLowerCase();
    const locName = localName(state.lang, c.name).toLowerCase();
    const locRel = localRelation(state.lang, c.relation).toLowerCase();
    return norm.includes(rawName) || (locName && norm.includes(locName)) || (locRel && norm.includes(locRel));
  });
}

async function ask(text) {
  if (!text.trim()) return;
  bubble("me", text);
  const pending = bubble("helper", html`<span class="typing"><i></i><i></i><i></i></span>`);
  const direct = !state.joyOpen && matchLocalContact(text);
  if (direct) {
    const res = await api(`/v1/link/${state.token}/call`, { method: "POST", body: { member_id: direct.id } }).catch(() => null);
    callBubble(direct, res?.tel ?? `tel:${direct.phone}`, pending);
    return;
  }
  try {
    const res = await api(`/v1/link/${state.token}/chat`, { method: "POST", body: { text, language: state.lang } });
    const contact = res.action?.call && state.data.contacts.find((c) => c.id === res.action.call);
    state.joyOpen = Boolean(res.joy?.open);
    if (contact) {
      callBubble(contact, res.action.tel ?? `tel:${contact.phone}`, pending);
    } else if (res.joy) {
      pending.innerHTML = html`${res.reply}${res.link ? html`<a class="call-now joy-link" href="${res.link.url}" ${res.link.url.startsWith("/") ? "" : raw('target="_blank" rel="noopener"')}>▶ ${res.link.label}</a>` : ""}`.__html;
      speak(res.reply);
    } else if (res.reply && !res.choices) {
      pending.textContent = res.reply;
      speak(res.reply);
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
  $("#contacts").innerHTML = join(
    contacts.map((c, i) => {
      const dName = localName(state.lang, c.name);
      const rel = localRelation(state.lang, c.relation);
      return html`
        <button class="contact" type="button" data-id="${c.id}" aria-label="${state.t.call} ${dName}" style="--i:${i}">
          <span class="avatar" style="background:${COLORS[i % COLORS.length]}">${dName.slice(0, 1)}</span>
          <span class="contact-info">
            <strong class="contact-name">${dName}</strong>
            ${rel ? html`<span class="contact-rel">${rel}</span>` : ""}
          </span>
          <span class="call-pill">📞 ${state.t.tapToCall}</span>
        </button>`;
    }),
  );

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

function messageItems() {
  return [
    ...state.postcards.map((p) => ({
      from: localName(state.lang, p.from),
      text: p.audio_seconds && p.original_text === "🎤" ? `🎙️ ${p.audio_seconds}s` : localMessage(state.lang, p.translated_text || p.original_text || p.text),
      voice: p.audio_seconds ? p.id : null,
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
  $("#messages-heading").textContent = `💌 ${state.t.messages}`;
  $("#messages-list").innerHTML = join(
    items.map(
      (m, i) => html`
        <div class="message">
          <div class="text">
            <div class="from">${m.from}</div>
            <div class="msg-body">${m.text}</div>
          </div>
          <button type="button" class="play-btn" data-play="${i}" aria-label="${state.t.play}">
            <span aria-hidden="true">${m.voice ? "▶️" : "🔊"}</span> <span>${state.t.play}</span>
          </button>
        </div>`,
    ),
  );
  mountVoiceNotes(state.token, state.data, state.lang);
}

const GAMES_LABEL = { "en-IN": "Games", "ta-IN": "விளையாட்டு", "hi-IN": "खेल", "ml-IN": "കളികൾ" };

function renderChrome() {
  const { t, lang } = state;
  document.documentElement.lang = lang.slice(0, 2);
  $("#games-label").textContent = GAMES_LABEL[lang] ?? GAMES_LABEL["en-IN"];
  $("#games-link").href = state.token ? `/games?t=${state.token}` : "/games";
  $("#back-raag").textContent = `← ${brandName(lang)}`;
  $("#foot-raag").textContent = brandName(lang);
  document.title = document.title.replace(/^[^·]+·/, `${brandName(lang)} ·`);
  $(".elder-top-bar .tour-help")?.remove();
  $("#games-link").after(helpButton(lang, () => tour("elder", ELDER_TOUR, { lang: state.lang, force: true })));
  const elderName = state.data ? localName(lang, state.data.name) : "";
  $("#hello").textContent = elderName ? `${t.hello}, ${elderName}` : t.hello;
  $("#when").textContent = new Date().toLocaleDateString(speechCode(lang), {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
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
  if (!state.data) return;
  renderContacts();
  renderMessages();
  $("#chat").innerHTML = "";
  bubble("helper", state.t.ask);
  speak(state.t.ask);
}

function setupVoice() {
  const mic = $("#mic");
  if (window.RaagNative) return;
  if (!canHear()) {
    mic.onclick = () => toast(MIC_BLOCKED[state.lang] ?? MIC_BLOCKED["en-IN"]);
    return;
  }
  mic.onclick = async () => {
    if (state.hearing) return;
    state.hearing = true;
    mic.classList.add("on");
    $("#say").placeholder = state.t.listening;
    const text = await hear(state.lang).catch(() => null);
    state.hearing = false;
    mic.classList.remove("on");
    $("#say").placeholder = state.t.placeholder;
    if (text) ask(text);
    else speak(state.t.sayAgain);
  };
}

function noLink() {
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
  tour("elder", ELDER_TOUR, { lang: state.lang });
}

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

$("#quick-asks")?.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-say]");
  if (b) ask(b.dataset.say);
});

$("#messages").addEventListener("click", (ev) => {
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

setupVoice();
load();
