import { esc, html, join, raw } from "../lib.js";
import { languageName } from "../languages.js";
import { tr } from "./ui.js";

const QUICK = {
  "en-IN": ["Yes, thank you", "Okay", "Later", "No"],
  "hi-IN": ["Haan, thank you", "Theek hai", "Baad mein", "Nahi"],
  "ta-IN": ["Aama, nandri", "Seri", "Apram", "Illai"],
  "ml-IN": ["Athe, nanni", "Sheri", "Pinne", "Illa"],
  "bn-IN": ["হ্যাঁ, ধন্যবাদ", "ঠিক আছে", "পরে", "না"],
  "gu-IN": ["હા, આભાર", "સારું", "પછી", "ના"],
  "kn-IN": ["ಹೌದು, ಧನ್ಯವಾದ", "ಸರಿ", "ಆಮೇಲೆ", "ಇಲ್ಲ"],
  "mr-IN": ["होय, धन्यवाद", "ठीक आहे", "नंतर", "नाही"],
  "od-IN": ["ହଁ, ଧନ୍ୟବାଦ", "ଠିକ୍ ଅଛି", "ପରେ", "ନାହିଁ"],
  "pa-IN": ["ਹਾਂ ਜੀ, ਧੰਨਵਾਦ", "ਠੀਕ ਹੈ", "ਬਾਅਦ ਵਿੱਚ", "ਨਹੀਂ"],
  "te-IN": ["అవును, ధన్యవాదాలు", "సరే", "తర్వాత", "లేదు"],
};
let quick = QUICK["ta-IN"];
const MIC = (action, attrs) => raw(`<button type="button" class="btn sm" data-action="${action}" ${attrs}>🎙️ ${esc(tr("Say it"))}</button>`);
const PURPOSE_LABEL = {
  reminders: "Reminder call",
  consent: "Consent call",
  practice: "Practice call",
  emergency_callback: "Safety callback",
  order_confirm: "Order check",
  shop_order: "Call to the shop",
  order_update: "Order update",
  delivery_followup: "Delivery check",
};

const say = (who, text, cls = "") => (text ? html`<div class="say ${cls}" data-line="${text}"><div class="who">${tr(who)}</div>${text}<div class="said" lang="${lineLang}"></div></div>` : raw(""));
let lineLang = "ta-IN";

function replyBox(key, placeholder) {
  return html`
    <input data-reply="${key}" placeholder="${tr(placeholder)}" aria-label="${tr("Reply")}">
    <div class="quick">${MIC("hear-reply", `data-key="${esc(key)}"`)}${join(quick.map((q) => html`<button type="button" class="btn sm" data-action="quick" data-key="${key}" data-text="${q}">${q}</button>`))}</div>`;
}

function checkInBox(item, children) {
  const id = item.event_id;
  return html`
    <div class="checkin" data-checkin="${id}">
      <div class="say"><div class="who">${tr("Helper asks")}</div>${(item.questions || []).map((q) => q.text ?? q).join(" · ")}</div>
      <div class="voice-checkin">${MIC("hear-checkin", `data-event="${id}"`)}<span class="muted">${tr("Answer by voice: she speaks, Raag picks out what to save.")}</span></div>
      <ul class="rows captured" data-captured="${id}"></ul>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
        <input data-field="mood" type="number" min="1" max="5" placeholder="${tr("Mood 1–5")}">
        <input data-field="mood_words" placeholder="${tr("In her words")}">
        <input data-field="bp" placeholder="${tr("BP e.g. 138/88")}">
        <input data-field="expense" type="number" min="0" placeholder="${tr("Spent ₹")}">
        <input data-field="expense_category" placeholder="${tr("On what (medicine…)")}">
        <input data-field="need" placeholder="${tr("Needs (e.g. dosa)")}">
        <input data-field="story" placeholder="${tr("Story she told")}" style="grid-column:1/-1">
        <select data-field="story_for" style="grid-column:1/-1;border-radius:10px;padding:8px">
          <option value="">${tr("Story for the family")}</option>
          ${join(children.map((c) => html`<option value="${c.id}">${tr("Bedtime story for {name}", { name: c.name })}</option>`))}
        </select>
        <label style="grid-column:1/-1;font-size:13px"><input type="checkbox" data-field="hold"> ${tr("\"Don't tell {name}\" (hold back non-urgent items)", { name: window.__raagCtx.owner()?.name ?? "" })}</label>
      </div>
      ${replyBox(id, "Anything else she said…")}
    </div>`;
}

function quoteBox() {
  return html`
    <div data-quote style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
      <input data-field="price" type="number" min="0" placeholder="${tr("Shop's price ₹")}">
      <input data-field="eta" type="number" min="0" placeholder="${tr("Delivery in minutes")}">
      <label style="grid-column:1/-1;font-size:13px"><input type="checkbox" data-field="available" checked> ${tr("Items available")}</label>
    </div>`;
}

const TOOL_ARG = { set_speech_rate: "rate" };

function toolBox(item) {
  if (item.answers) {
    return html`<select data-tool="${item.tool}" data-arg="${TOOL_ARG[item.tool] ?? "answer"}" style="width:100%;border-radius:10px;padding:8px;margin-bottom:8px"><option value="">${tr("— her answer —")}</option>${join(item.answers.map((a) => html`<option>${a}</option>`))}</select>`;
  }
  return html`<div data-tool-args="${item.tool}" style="display:flex;gap:6px;margin-bottom:8px">${join((item.args || []).map((a) => html`<input type="time" data-arg="${a}" aria-label="${a}">`))}</div>`;
}

function itemBlock(item, children) {
  if (item.tool) return raw(say("Helper", item.prompt).__html + toolBox(item).__html);
  if (item.event_id === undefined && item.name) return say("Order", `${item.qty ?? 1} × ${item.name}`);
  if (item.event_id === undefined) return raw(say("Helper", item.prompt).__html + (item.expects_answer ? replyBox(item.key, "What she says…").__html : ""));
  if (item.kind === "check_in") return raw(say("Helper", item.prompt).__html + checkInBox(item, children).__html);
  return raw(say("Helper", item.prompt).__html + (item.expects_answer ? replyBox(item.event_id, "What she says…").__html : ""));
}

const langOf = (s) => (s.language ? languageName(s.language) : tr("her language"));

export function renderPhone(call, children) {
  if (!call) {
    return html`<div class="phone"><h2>${tr("Phone simulator")}</h2><p class="muted">${tr("No call right now. Move the demo clock to a reminder time (9 am, 6:30 pm, 9 pm).")}</p></div>`;
  }
  const s = call.script || {};
  quick = QUICK[s.language] ?? QUICK["en-IN"];
  lineLang = s.language ?? "ta-IN";
  const items = Array.isArray(s.items) ? s.items : [];
  return html`
    <div class="phone" data-call="${call.id}">
      <h2><span><span class="ring">📞</span> ${tr(PURPOSE_LABEL[call.purpose] ?? call.purpose)}</span><small class="muted">${call.purpose === "shop_order" ? tr("for {name}", { name: call.member }) : tr("to {name}", { name: call.member })}${call.attempt > 1 ? ` · ${tr("try {n}", { n: call.attempt })}` : ""}</small></h2>
      <button type="button" class="btn primary play-call" data-action="play-call" data-call="${call.id}">🔊 ${tr("Hear the call in {language}", { language: langOf(s) })}</button>
      ${say("Helper", s.greeting)}
      ${join((Array.isArray(s.lines) ? s.lines : []).map((line) => say("Helper", line)))}
      ${s.family_message ? say("Family message", s.family_message.text, "family") : ""}
      ${say("Message", s.message)}
      ${s.safety_refresh ? say("Safety basics", s.safety_refresh) : ""}
      ${join(items.map((i) => itemBlock(i, children)))}
      ${s.prompt ? raw(say("Helper", s.prompt).__html + (s.expects_answer ? replyBox(s.reply_key ?? 0, "What she says…").__html : "")) : ""}
      ${s.tool === "quote" ? quoteBox() : ""}
      ${s.delivery_address ? say("Address (shared after approval)", s.delivery_address) : ""}
      ${say("Helper", s.closing)}
      <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap">
        <button class="btn ok" data-action="answer" data-call="${call.id}">${tr("Hang up (answered)")}</button>
        <button class="btn" data-action="noanswer" data-call="${call.id}">${tr("Didn't answer")}</button>
      </div>
      <p class="muted" style="margin-top:8px;font-size:12px">${tr("Shown in English. Press 🔊 to hear it the way she does, in {language}, then answer with 🎙️.", { language: langOf(s) })}</p>
    </div>`;
}

function num(root, field) {
  const v = root.querySelector(`[data-field="${field}"]`)?.value;
  return v === undefined || v === "" ? null : Number(v);
}
const text = (root, field) => root.querySelector(`[data-field="${field}"]`)?.value?.trim() || "";

function checkInTools(box) {
  const eventId = Number(box.dataset.checkin);
  const tools = [];
  const add = (name, args) => tools.push({ name, args, event_id: eventId });
  const mood = num(box, "mood");
  if (mood) add("log_mood", { score: mood, words: text(box, "mood_words") || null });
  const bp = text(box, "bp").match(/(\d{2,3})\s*\D+\s*(\d{2,3})/);
  if (bp) add("log_reading", { kind: "bp", systolic: Number(bp[1]), diastolic: Number(bp[2]) });
  const spent = num(box, "expense");
  if (spent) add("log_expense", { amount_paise: Math.round(spent * 100), category: text(box, "expense_category") || null, note: null });
  if (text(box, "need")) add("create_need", { text: text(box, "need"), category: null });
  if (text(box, "story")) {
    const forChild = num(box, "story_for");
    add("save_story", { text: text(box, "story"), kind: forChild ? "bedtime" : "story", for_child_id: forChild });
  }
  if (box.querySelector('[data-field="hold"]')?.checked) add("hold_back", { items: ["mood", "reading", "expense", "need"] });
  return tools;
}

export function collectAnswer(root) {
  const replies = {};
  root.querySelectorAll("[data-reply]").forEach((i) => {
    if (i.value.trim()) replies[i.dataset.reply] = i.value.trim();
  });
  const tools = [];
  root.querySelectorAll("[data-checkin]").forEach((box) => tools.push(...checkInTools(box)));
  root.querySelectorAll("select[data-tool]").forEach((sel) => {
    if (sel.value) tools.push({ name: sel.dataset.tool, args: { [sel.dataset.arg]: sel.value } });
  });
  root.querySelectorAll("[data-tool-args]").forEach((box) => {
    const args = Object.fromEntries([...box.querySelectorAll("[data-arg]")].map((i) => [i.dataset.arg, i.value]));
    if (Object.values(args).every(Boolean)) tools.push({ name: box.dataset.toolArgs, args });
  });
  const quote = root.querySelector("[data-quote]");
  if (quote) {
    const price = num(quote, "price");
    tools.push({ name: "quote", args: { price_paise: price == null ? null : Math.round(price * 100), eta_minutes: num(quote, "eta"), available: quote.querySelector('[data-field="available"]').checked } });
  }
  return { replies, tools };
}
