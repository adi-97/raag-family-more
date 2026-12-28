import { fill, html, istStamp, join } from "../lib.js";
import { canHear, hear, speak } from "../talk.js";
import { gameTiles, soloActions, soloCard } from "./kids-games.js";
import { BURST_MS, burst, chooseKidTheme, hero, kidClasses, setKidsDefault, themeMenu } from "./kids-look.js";
import { playActions, playCard, watchPlay } from "./play.js";
import { askCard, questionActions, storiesCard, watchQuestions } from "./questions.js";
import { empty, memberOptions } from "./ui.js";

const NOTES_SHOWN = 3;
const PLACE_KEY = "raag.kidPlace";
const SECTIONS = {
  day: { icon: "☀️", label: "My day" },
  games: { icon: "🎲", label: "Games" },
  talk: { icon: "💌", label: "Talk with {name}", elder: true },
  stories: { icon: "📖", label: "Stories", elder: true },
};

function savedPlace() {
  try {
    return JSON.parse(sessionStorage.getItem(PLACE_KEY)) ?? {};
  } catch {
    return {};
  }
}

const place = savedPlace();
const state = { kidId: place.kidId ?? null, section: place.section ?? {}, cards: new Map(), sent: [], answer: null, busy: new Set(), pop: false };

const base = (ctx, id) => ctx.kidBase ?? `/v1/families/${ctx.familyId}/kids/${id}`;
const kidsOf = (ctx) => ctx.members("child");
const current = (ctx) => kidsOf(ctx).find((k) => k.id === state.kidId) ?? kidsOf(ctx)[0];
const screenOf = (ctx) => ctx.extra.kids?.screen;

function consentCard(ctx, kid) {
  if (ctx.kidBase) return html`<div class="card kids">${empty(ctx.tr("Your corner opens once your mum or dad says yes in Raag."))}</div>`;
  return html`<div class="card">
    <h2>🧒 ${kid.name}</h2>
    <p class="muted">${ctx.tr("{name} joined. Add their birthday and your consent to open their Kids corner.", { name: kid.name })}</p>
    <form class="form" data-form="kid-consent">
      <label class="field">${ctx.tr("Birth date")}<input name="birth_date" type="date" required></label>
      <label class="field">${ctx.tr("Parent giving consent")}<select name="parent_id">${memberOptions(ctx.members("me", "adult"), ctx.owner?.()?.id)}</select></label>
      <label class="check full"><input type="checkbox" name="agree" required> ${ctx.tr("I am this child's parent or guardian and agree to keep their name and birthday in Raag. They are never called or messaged.")}</label>
      <div class="actions"><button class="btn primary">${ctx.tr("Save")}</button></div>
    </form>
  </div>`;
}
const voice = (ctx, id) => (ctx.kidBase ? `${ctx.kidBase}/speak` : `/v1/families/${ctx.familyId}/members/${id}/speak`);

function rememberPlace() {
  sessionStorage.setItem(PLACE_KEY, JSON.stringify({ kidId: state.kidId, section: state.section }));
}

const sectionsFor = (screen) => Object.keys(SECTIONS).filter((id) => screen.grandparent || !SECTIONS[id].elder);

function sectionOf(screen) {
  const open = sectionsFor(screen);
  const first = screen.mode === "little" && screen.grandparent ? "talk" : "day";
  return open.find((id) => id === state.section[screen.child.id]) ?? first;
}

function earn(ctx, add = true) {
  if (add) screenOf(ctx).stars_week += 1;
  state.pop = true;
  ctx.render();
  burst(document.querySelector(".kids-stats .stat"));
  setTimeout(() => {
    state.pop = false;
  }, BURST_MS);
}

async function optimistic(ctx, key, apply, send, undo, explain = (err) => err.message) {
  if (state.busy.has(key)) return;
  state.busy.add(key);
  apply();
  ctx.render();
  try {
    const result = await send();
    await ctx.refresh();
    return result;
  } catch (err) {
    undo();
    ctx.render();
    ctx.toast(explain(err));
  } finally {
    state.busy.delete(key);
  }
}

function skeleton(n = 2) {
  return html`${join(Array.from({ length: n }, () => html`<li class="row skel"><div class="main"><span class="bar"></span><span class="bar short"></span></div></li>`))}`;
}

function switcher(ctx, kid) {
  return html`
    <div class="kids-switch">
      <div class="kid-picks">
        ${join(kidsOf(ctx).map((k) => html`<button type="button" class="kid-pick ${k.id === kid.id ? "on" : ""}" aria-pressed="${k.id === kid.id}" data-action="pick" data-id="${k.id}">🧒 ${k.name}</button>`))}
      </div>
      ${themeMenu(ctx, kid)}
    </div>`;
}

function sectionTabs(ctx, screen, open) {
  const name = screen.grandparent?.word;
  return html`<div class="kids-tabs" role="tablist">${join(
    sectionsFor(screen).map((id) => html`<button type="button" class="kids-tab ${id === open ? "on" : ""}" role="tab" aria-selected="${id === open}" data-action="section" data-section="${id}"><span aria-hidden="true">${SECTIONS[id].icon}</span> ${ctx.tr(SECTIONS[id].label, { name })}</button>`),
  )}</div>`;
}

function listen(ctx, screen, text, language, label = "🔊") {
  return html`<button class="btn sm kid-say" data-action="say" data-text="${text}" data-lang="${language}" aria-label="${ctx.tr("Listen")}">${label}</button>`;
}

function inbox(ctx, screen) {
  const g = screen.grandparent;
  const rows = screen.postcards.map((p) => ({ text: p.text, lang: screen.child.language }));
  return html`
    <ul class="rows">
      ${rows.length ? join(rows.map((r) => html`<li class="row"><div class="main"><span class="text">${r.text}</span></div><div class="side">${listen(ctx, screen, r.text, r.lang)}</div></li>`)) : html`<li class="row"><div class="main">${empty(fill(ctx.tr("Nothing from {name} yet"), { name: g.word }))}</div></li>`}
      ${join(state.sent.filter((s) => s.kid === screen.child.id).map((s) => html`<li class="row mine ${s.failed ? "failed" : ""}"><div class="main"><span class="text">${s.text}</span></div><div class="side">✓</div></li>`))}
    </ul>`;
}

function talk(ctx, screen, mode) {
  const g = screen.grandparent;
  return html`
    <ul class="rows">
      <li class="row"><div class="main">
        <form class="update" data-form="write">
          <input name="text" data-keep="write-${screen.child.id}" maxlength="500" placeholder="${fill(ctx.tr("Write to {name}"), { name: g.word })}" aria-label="${fill(ctx.tr("Write to {name}"), { name: g.word })}" autocomplete="off">
          <button class="btn primary">${ctx.tr("Send")}</button>
          ${mode === "little" ? "" : html`<button type="button" class="btn" data-action="send-riddle" aria-label="${ctx.tr("Riddle")}">🧩</button>`}
        </form>
      </div></li>
      <li class="row kids-voice-row"><div class="main">
        <button class="mic-big ${state.busy.has("mic") ? "live" : ""}" data-action="mic" ${canHear() ? "" : "disabled"} aria-label="${ctx.tr("Speak")}">🎙️</button>
      </div><div class="side"><button class="btn" data-action="call-request">📞 ${fill(ctx.tr("I want to call {name}"), { name: g.word })}</button></div></li>
    </ul>`;
}

function tasks(ctx, screen, mode) {
  const rows = screen.tasks;
  return html`
    <ul class="rows">
      ${rows.length ? join(rows.map((t) => html`<li class="row task ${t.done ? "done" : ""}"><div class="main"><strong>${ctx.local(t.title)}</strong></div><div class="side"><button class="tick ${t.done ? "on" : ""}" data-action="done" data-id="${t.reminder_id}" aria-pressed="${t.done}" aria-label="${t.title}" ${t.done ? "disabled" : ""}>✓</button></div></li>`)) : html`<li class="row"><div class="main">${empty(ctx.tr("Nothing yet"))}</div></li>`}
      ${mode === "teen" ? html`<li class="row"><div class="main"><form class="update" data-form="add-task"><input name="title" data-keep="task-${screen.child.id}" maxlength="120" placeholder="${ctx.tr("Add a task")}" aria-label="${ctx.tr("Add a task")}" autocomplete="off" required><input type="time" name="at" value="17:00" aria-label="${ctx.tr("Time")}"><button class="btn primary">＋</button></form></div></li>` : ""}
    </ul>`;
}

function word(ctx, screen) {
  const w = screen.word;
  if (!w) return "";
  return html`
    <ul class="rows">
      <li class="row word ${w.done ? "done" : ""}"><div class="main"><strong class="big-word">${w.word}</strong><small>${w.meaning}</small></div>
        <div class="side">${listen(ctx, screen, w.word, w.language)}<button class="btn primary ${state.busy.has("word") ? "busy" : ""}" data-action="say-word" ${canHear() && !w.done ? "" : "disabled"}>🎙️ ${ctx.tr("Say it")}</button></div></li>
    </ul>`;
}

function riddle(ctx, screen) {
  const r = screen.riddle;
  return html`
    <ul class="rows">
      <li class="row ${r.done ? "done" : ""}"><div class="main"><span class="text">${r.question}</span>${state.answer ? html`<small class="${state.answer.correct ? "good" : ""}">${state.answer.correct ? ctx.tr("Right! ⭐") : state.answer.answer ?? ctx.tr("Try again")}${state.answer.correct && state.answer.answer ? ` · ${state.answer.answer}` : ""}</small>` : ""}</div>
        <div class="side">${listen(ctx, screen, r.question, r.language)}</div></li>
      ${r.done ? "" : html`<li class="row"><div class="main"><form class="update" data-form="riddle"><input name="text" data-keep="riddle-${screen.child.id}" maxlength="200" placeholder="${ctx.tr("Your answer")}" aria-label="${ctx.tr("Your answer")}" autocomplete="off"><button class="btn primary">${ctx.tr("Send")}</button><button type="button" class="btn" data-action="reveal">${ctx.tr("Show answer")}</button></form></div></li>`}
    </ul>`;
}

function tell(ctx, screen) {
  const prompt = ctx.tr("What happened today?");
  return html`
    <form class="update" data-form="note">
      <input name="text" data-keep="note-${screen.child.id}" maxlength="500" placeholder="${prompt}" aria-label="${prompt}" autocomplete="off">
      <button class="btn primary">${ctx.tr("Send")}</button>
      <button type="button" class="btn ${state.busy.has("mic-note") ? "live" : ""}" data-action="mic-note" ${canHear() ? "" : "disabled"} aria-label="${ctx.tr("Speak")}">🎙️</button>
    </form>
    ${screen.updates.length ? html`<ul class="rows">${join(screen.updates.map((u) => html`<li class="row"><div class="main"><span class="text">${u.text}</span><small>${istStamp(u.created_at_ist)}</small></div></li>`))}</ul>` : ""}`;
}

function section(icon, title, body) {
  return html`<section class="kids-sec"><h3><span class="kids-sec-ico" aria-hidden="true">${icon}</span> ${title}</h3>${body}</section>`;
}

async function loadCards(ctx, kid) {
  if (state.cards.has(kid.id)) return;
  state.cards.set(kid.id, null);
  try {
    state.cards.set(kid.id, (await ctx.api(`${base(ctx, kid.id)}/cards`)).cards);
  } catch {
    state.cards.set(kid.id, []);
  }
  ctx.render();
}

const refusal = (ctx, screen) => (err) => (err.message.startsWith("That one is a question for") ? ctx.tr("That one is a question for {parent}. Ask them first.", { parent: screen.parent }) : err.message);

async function sendText(ctx, text, riddle) {
  const screen = screenOf(ctx);
  const clean = text.trim();
  if (!screen || !clean) return;
  const item = { kid: screen.child.id, text: clean };
  const sent = await optimistic(
    ctx,
    "send",
    () => state.sent.push(item),
    () => ctx.api(`${base(ctx, screen.child.id)}/postcards`, { method: "POST", body: { text: clean, riddle } }),
    () => state.sent.splice(state.sent.indexOf(item), 1),
    refusal(ctx, screen),
  );
  if (sent) ctx.toast(fill(ctx.tr("Sent to {name}"), { name: screen.grandparent.word }));
}

async function sendNote(ctx, text) {
  const screen = screenOf(ctx);
  const clean = text.trim();
  if (!screen || !clean) return;
  const before = screen.updates;
  const saved = await optimistic(
    ctx,
    "note",
    () => {
      screen.updates = [{ text: clean, created_at_ist: ctx.nowIst }, ...before].slice(0, NOTES_SHOWN);
    },
    () => ctx.api(`${base(ctx, screen.child.id)}/updates`, { method: "POST", body: { text: clean } }),
    () => {
      screen.updates = before;
    },
    refusal(ctx, screen),
  );
  if (saved) ctx.toast(ctx.tr("The family can see it now"));
}

async function hearThen(ctx, key, send) {
  const screen = screenOf(ctx);
  if (state.busy.has(key)) return;
  state.busy.add(key);
  ctx.render();
  const text = await hear(screen.child.language, `${base(ctx, screen.child.id)}/hear`).catch(() => null);
  state.busy.delete(key);
  ctx.render();
  if (!text) return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
  return send(ctx, text);
}

function dayPanel(ctx, screen) {
  const little = screen.mode === "little";
  return html`<div class="kids-panel">
    ${little ? "" : section("✅", ctx.tr("My tasks"), tasks(ctx, screen, screen.mode))}
    ${little || !screen.word ? "" : section("🗣️", ctx.tr("Word of the day"), word(ctx, screen))}
    ${section("✏️", ctx.tr("Tell the family"), tell(ctx, screen))}
  </div>`;
}

function gamesPanel(ctx, screen) {
  const g = screen.grandparent;
  return html`
    <h3 class="kids-group">${ctx.tr("Play by myself")}</h3>
    <div class="kids-panel">
      ${soloCard(ctx, screen)}
      ${screen.mode === "little" ? "" : section("🧩", ctx.tr("Riddle"), riddle(ctx, screen))}
      ${gameTiles(ctx, screen)}
    </div>
    ${g ? html`<h3 class="kids-group">${ctx.tr("Play with {name}", { name: g.word })}</h3><div class="kids-panel">${playCard(ctx, screen)}</div>` : ""}`;
}

function talkPanel(ctx, screen) {
  const title = fill(ctx.tr("Talk with {name}"), { name: screen.grandparent.word });
  return html`<div class="kids-panel">
    ${section("💌", title, html`${inbox(ctx, screen)}${talk(ctx, screen, screen.mode)}`)}
    ${askCard(ctx, screen)}
  </div>`;
}

const PANELS = {
  day: dayPanel,
  games: gamesPanel,
  talk: talkPanel,
  stories: (ctx, screen) => html`<div class="kids-panel">${storiesCard(ctx, screen, state.cards.get(screen.child.id) ?? [])}</div>`,
};

export default {
  id: "kids",
  label: "Kids",
  themeClasses(ctx) {
    if (!ctx.familyId) return null;
    setKidsDefault(ctx.prefs().themes?.kids);
    const id = current(ctx)?.id ?? (ctx.data ? null : state.kidId);
    return id ? kidClasses(id) : null;
  },
  async load(ctx) {
    const members = ctx.data?.members ?? (await ctx.api(`/v1/families/${ctx.familyId}/dashboard`)).members;
    const kids = members.filter((m) => m.role === "child");
    const kid = kids.find((k) => k.id === state.kidId) ?? kids[0];
    if (!kid) return { screen: null };
    state.kidId = kid.id;
    let blocked = false;
    const screen = await ctx.api(base(ctx, kid.id)).catch((err) => {
      blocked = /consent/.test(err.message);
      return null;
    });
    rememberPlace();
    if (screen?.grandparent) {
      watchPlay(ctx, kid);
      watchQuestions(ctx, kid.id);
      if (sectionOf(screen) === "stories") loadCards(ctx, kid);
    }
    return { screen, blocked };
  },
  render(ctx) {
    const kid = current(ctx);
    const screen = screenOf(ctx);
    if (!kid) return html`<div class="card">${empty(ctx.tr("Nothing yet"))}</div>`;
    if (!screen && ctx.extra.kids?.blocked) return consentCard(ctx, kid);
    if (!screen) return html`<div class="card kids"><ul class="rows">${skeleton(4)}</ul></div>`;
    const open = sectionOf(screen);
    return html`
      <div class="kids kids-${screen.mode}">
        ${switcher(ctx, kid)}
        ${hero(ctx, kid, screen, state.pop)}
        ${sectionTabs(ctx, screen, open)}
        ${PANELS[open](ctx, screen)}
      </div>`;
  },
  forms: {
    "kid-consent": (ctx, data) => {
      const kid = current(ctx);
      const body = { parent_id: Number(data.get("parent_id")), birth_date: String(data.get("birth_date") ?? ""), agree: data.get("agree") === "on" };
      return ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/kids/${kid.id}/consent`, { method: "POST", body }), ctx.tr("Kids corner opened."));
    },
    write: (ctx, data, form) => {
      const text = String(data.get("text") ?? "");
      form.reset();
      return sendText(ctx, text, false);
    },
    note: (ctx, data, form) => {
      const text = String(data.get("text") ?? "");
      form.reset();
      return sendNote(ctx, text);
    },
    "add-task": async (ctx, data, form) => {
      const screen = screenOf(ctx);
      const title = String(data.get("title") ?? "").trim();
      if (!screen || !title) return;
      form.reset();
      await ctx.run(() => ctx.api(`${base(ctx, screen.child.id)}/tasks`, { method: "POST", body: { title, at: String(data.get("at") || "17:00") } }), null);
    },
    riddle: async (ctx, data, form) => {
      const screen = screenOf(ctx);
      const text = String(data.get("text") ?? "").trim();
      if (!screen || !text) return;
      form.reset();
      const result = await optimistic(
        ctx,
        "riddle",
        () => {},
        () => ctx.api(`${base(ctx, screen.child.id)}/riddle/answer`, { method: "POST", body: { text } }),
        () => {},
      );
      state.answer = result ?? null;
      if (result?.earned) earn(ctx, false);
      else ctx.render();
    },
  },
  actions: {
    ...playActions,
    ...questionActions,
    ...soloActions,
    section(ctx, d) {
      const screen = screenOf(ctx);
      if (!screen || !SECTIONS[d.section]) return;
      state.section[screen.child.id] = d.section;
      rememberPlace();
      ctx.render();
      if (d.section === "stories") loadCards(ctx, screen.child);
    },
    theme(ctx, d) {
      const kid = current(ctx);
      if (!kid) return;
      chooseKidTheme(kid.id, d.theme);
      ctx.dress();
      ctx.render();
    },
    pick(ctx, d) {
      state.kidId = Number(d.id);
      state.answer = null;
      rememberPlace();
      delete ctx.extra.kids;
      ctx.dress();
      ctx.render();
      ctx.refresh();
    },
    "send-riddle"(ctx, d, button) {
      const input = button.form?.elements.text;
      const text = input?.value ?? "";
      if (input) input.value = "";
      return sendText(ctx, text, true);
    },
    say(ctx, d) {
      const screen = screenOf(ctx);
      return speak(d.text, d.lang, voice(ctx, screen.child.id));
    },
    done(ctx, d) {
      const screen = screenOf(ctx);
      const task = screen.tasks.find((t) => t.reminder_id === Number(d.id));
      return optimistic(
        ctx,
        `task${d.id}`,
        () => {
          task.done = true;
          earn(ctx);
        },
        () => ctx.api(`${base(ctx, screen.child.id)}/tasks/${d.id}/done`, { method: "POST" }),
        () => {
          task.done = false;
          screen.stars_week -= 1;
        },
      );
    },
    async "call-request"(ctx) {
      const screen = screenOf(ctx);
      try {
        await ctx.api(`${base(ctx, screen.child.id)}/call-request`, { method: "POST" });
        ctx.toast(fill(ctx.tr("Asked {parent} to call {name}"), { parent: screen.parent, name: screen.grandparent.word }));
      } catch (err) {
        ctx.toast(err.message);
      }
    },
    mic: (ctx) => hearThen(ctx, "mic", (c, text) => sendText(c, text, false)),
    "mic-note": (ctx) => hearThen(ctx, "mic-note", sendNote),
    async "say-word"(ctx) {
      const screen = screenOf(ctx);
      if (state.busy.has("word")) return;
      state.busy.add("word");
      ctx.render();
      const text = await hear(screen.grandparent.language, `${base(ctx, screen.child.id)}/hear`).catch(() => null);
      state.busy.delete("word");
      if (!text) {
        ctx.render();
        return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
      }
      const result = await ctx.api(`${base(ctx, screen.child.id)}/word/check`, { method: "POST", body: { text } }).catch((err) => ctx.toast(err.message));
      if (result?.correct) {
        screen.word.done = true;
        earn(ctx);
        ctx.toast(ctx.tr("Right! ⭐"));
        ctx.refresh();
      } else {
        ctx.render();
        if (result) ctx.toast(ctx.tr("Try again"));
      }
    },
    async reveal(ctx) {
      const screen = screenOf(ctx);
      state.answer = await ctx.api(`${base(ctx, screen.child.id)}/riddle/answer`, { method: "POST", body: { text: "?", reveal: true } }).catch(() => null);
      ctx.render();
    },
  },
};
