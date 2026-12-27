import { fill, html, join, raw } from "../lib.js";
import { canHear, hear, speak } from "../talk.js";
import { playActions, playCard, watchPlay } from "./play.js";
import { questionActions, questionCards } from "./questions.js";
import { empty } from "./ui.js";

const BURST = 6;
const BURST_MS = 650;
const state = { kidId: null, cards: new Map(), sent: [], answer: null, busy: new Set(), pop: false };

const base = (ctx, id) => `/v1/families/${ctx.familyId}/kids/${id}`;
const kidsOf = (ctx) => ctx.members("child");
const current = (ctx) => kidsOf(ctx).find((k) => k.id === state.kidId) ?? kidsOf(ctx)[0];
const screenOf = (ctx) => ctx.extra.kids?.screen;
const voice = (ctx, id) => `/v1/families/${ctx.familyId}/members/${id}/speak`;

const HERO_ART = {
  space: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <circle cx="88" cy="28" r="16" fill="#fde047"/>
    <ellipse cx="88" cy="28" rx="26" ry="7" fill="none" stroke="#f97316" stroke-width="3.5" transform="rotate(-18 88 28)"/>
    <circle cx="24" cy="22" r="4" fill="#fef08a"/>
    <circle cx="52" cy="14" r="3" fill="#bae6fd"/>
    <circle cx="102" cy="70" r="3.5" fill="#fef08a"/>
    <path d="M28 74c8-24 26-42 46-48-4 20-20 38-46 48z" fill="#ffffff"/>
    <path d="M56 34c7-5 14-8 18-8 0 4-3 11-8 18z" fill="#fb7185"/>
    <circle cx="51" cy="49" r="7" fill="#38bdf8" stroke="#1e1b4b" stroke-width="2.5"/>
    <path d="M25 75l-10 9 5-14z" fill="#f97316"/>
    <path d="M28 72l-6 6 3-9z" fill="#fde047"/>
  </svg>`,
  sports: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <path d="M22 22h36v18c0 12-8 20-18 20s-18-8-18-20z" fill="#facc15" stroke="#854d0e" stroke-width="2.5"/>
    <path d="M22 26h-8c0 10 4 15 10 16M58 26h8c0 10-4 15-10 16" fill="none" stroke="#facc15" stroke-width="4" stroke-linecap="round"/>
    <rect x="35" y="60" width="10" height="10" fill="#ca8a04"/>
    <rect x="26" y="70" width="28" height="7" rx="3.5" fill="#854d0e"/>
    <circle cx="88" cy="56" r="21" fill="#ffffff" stroke="#0f291e" stroke-width="2.5"/>
    <polygon points="88,45 96,51 93,61 83,61 80,51" fill="#0f291e"/>
    <path d="M88 35v10M96 51l11-3M93 61l7 9M83 61l-7 9M80 51l-11-3" stroke="#0f291e" stroke-width="2"/>
  </svg>`,
  chalk: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <path d="M16 68a38 38 0 0 1 76 0" fill="none" stroke="#f43f5e" stroke-width="6" stroke-linecap="round"/>
    <path d="M24 68a30 30 0 0 1 60 0" fill="none" stroke="#f59e0b" stroke-width="6" stroke-linecap="round"/>
    <path d="M32 68a22 22 0 0 1 44 0" fill="none" stroke="#10b981" stroke-width="6" stroke-linecap="round"/>
    <path d="M40 68a14 14 0 0 1 28 0" fill="none" stroke="#3b82f6" stroke-width="6" stroke-linecap="round"/>
    <polygon points="96,14 100,24 111,25 103,32 105,43 96,37 87,43 89,32 81,25 92,24" fill="#facc15" stroke="#b45309" stroke-width="2"/>
    <circle cx="24" cy="72" r="10" fill="#ffffff"/>
    <circle cx="84" cy="72" r="10" fill="#ffffff"/>
  </svg>`,
  ocean: `<svg class="kids-art" viewBox="0 0 120 96" aria-hidden="true">
    <path d="M18 56c0-18 16-30 38-30 18 0 30 10 34 22l16-10-4 18 10 12-18-4c-6 8-19 12-38 12-22 0-38-8-38-20z" fill="#38bdf8" stroke="#0c2d48" stroke-width="2.5"/>
    <path d="M24 60c10 8 28 10 46 6" fill="none" stroke="#e0f2fe" stroke-width="4" stroke-linecap="round"/>
    <circle cx="36" cy="48" r="3.5" fill="#0c2d48"/>
    <path d="M33 56q5 5 11 0" fill="none" stroke="#0c2d48" stroke-width="2.5" stroke-linecap="round"/>
    <path d="M46 22q-4-10-12-10M50 22q4-12 13-10" fill="none" stroke="#bae6fd" stroke-width="3.5" stroke-linecap="round"/>
    <circle cx="96" cy="24" r="5" fill="#fde047"/>
    <circle cx="84" cy="16" r="3.5" fill="#bae6fd"/>
  </svg>`,
};

const THEMES = {
  space: { icon: "🚀", star: "⭐", streak: "🪐", label: "kidSpace" },
  sports: { icon: "⚽", star: "🏆", streak: "🔥", label: "kidSports" },
  chalk: { icon: "🖍️", star: "🌟", streak: "📚", label: "kidChalk" },
  ocean: { icon: "🐠", star: "🐚", streak: "🌊", label: "kidOcean" },
};
const themeKey = (id) => `raag.kidTheme.${id}`;
let familyTheme = "space";
const themeOf = (id) => [localStorage.getItem(themeKey(id)), familyTheme].find((t) => THEMES[t]) ?? "space";

function burst(el) {
  if (!el) return;
  for (let i = 0; i < BURST; i++) {
    const star = document.createElement("span");
    star.className = "burst";
    star.textContent = "⭐";
    star.style.setProperty("--a", `${(360 / BURST) * i}deg`);
    el.append(star);
    setTimeout(() => star.remove(), BURST_MS);
  }
}

function earn(ctx) {
  screenOf(ctx).stars_week += 1;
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
  const theme = themeOf(kid.id);
  return html`
    <div class="kids-switch" role="tablist">
      <div class="kid-picks">
        ${join(kidsOf(ctx).map((k) => html`<button class="kid-pick ${k.id === kid.id ? "on" : ""}" role="tab" aria-selected="${k.id === kid.id}" data-action="pick" data-id="${k.id}">🧒 ${k.name}</button>`))}
      </div>
      <div class="kid-themes" role="group" aria-label="${ctx.tr("Kids corner")}">
        ${join(Object.entries(THEMES).map(([name, t]) => html`<button class="kid-theme ${name === theme ? "on" : ""}" data-action="theme" data-theme="${name}" aria-pressed="${name === theme}"><span aria-hidden="true">${t.icon}</span> ${ctx.t[t.label]}</button>`))}
      </div>
    </div>`;
}

function hero(ctx, kid, screen) {
  const theme = themeOf(kid.id);
  const t = THEMES[theme];
  return html`
    <div class="kids-hero">
      <div class="kids-hero-copy">
        <h2 class="kids-greet">${ctx.tr("Hi, {name}!", { name: kid.name })}</h2>
        <div class="kids-stats">
          <span class="stat ${state.pop ? "pop" : ""}"><span aria-hidden="true">${t.star}</span> <b>${screen.stars_week}</b> <span class="stat-word">${ctx.tr("Stars")}</span></span>
          <span class="stat"><span aria-hidden="true">${t.streak}</span> <b>${screen.streak}</b> <span class="stat-word">${ctx.tr("Streak")}</span></span>
        </div>
      </div>
      <div class="kids-hero-art">${raw(HERO_ART[theme] ?? HERO_ART.space)}</div>
    </div>`;
}

function listen(ctx, screen, text, language, label = "🔊") {
  return html`<button class="btn sm kid-say" data-action="say" data-text="${text}" data-lang="${language}" aria-label="${ctx.tr("Listen")}">${label}</button>`;
}

function inbox(ctx, screen) {
  const g = screen.grandparent;
  const rows = [
    ...screen.postcards.map((p) => ({ key: `p${p.id}`, text: p.text, lang: screen.child.language })),
    ...screen.stories.map((s) => ({ key: `s${s.id}`, text: s.translated_text || s.text, lang: s.translated_text ? ctx.lang : s.language })),
  ];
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
          <input name="text" maxlength="500" placeholder="${fill(ctx.tr("Write to {name}"), { name: g.word })}" aria-label="${fill(ctx.tr("Write to {name}"), { name: g.word })}" autocomplete="off">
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
      ${rows.length ? join(rows.map((t) => html`<li class="row task ${t.done ? "done" : ""}"><div class="main"><strong>${t.title}</strong></div><div class="side"><button class="tick ${t.done ? "on" : ""}" data-action="done" data-id="${t.reminder_id}" aria-pressed="${t.done}" aria-label="${t.title}" ${t.done ? "disabled" : ""}>✓</button></div></li>`)) : html`<li class="row"><div class="main">${empty(ctx.tr("Nothing yet"))}</div></li>`}
      ${mode === "teen" ? html`<li class="row"><div class="main"><form class="update" data-form="add-task"><input name="title" maxlength="120" placeholder="${ctx.tr("Add a task")}" aria-label="${ctx.tr("Add a task")}" autocomplete="off" required><input type="time" name="at" value="17:00" aria-label="${ctx.tr("Time")}"><button class="btn primary">＋</button></form></div></li>` : ""}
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
      ${r.done ? "" : html`<li class="row"><div class="main"><form class="update" data-form="riddle"><input name="text" maxlength="200" placeholder="${ctx.tr("Your answer")}" aria-label="${ctx.tr("Your answer")}" autocomplete="off"><button class="btn primary">${ctx.tr("Send")}</button><button type="button" class="btn" data-action="reveal">${ctx.tr("Show answer")}</button></form></div></li>`}
    </ul>`;
}

function cardRows(ctx, screen) {
  const cards = state.cards.get(screen.child.id);
  return html`<ul class="rows">${cards ? (cards.length ? join(cards.map((c) => html`<li class="row"><div class="main"><span class="text">${c.text}</span></div><div class="side">${listen(ctx, screen, c.text, screen.child.language)}</div></li>`)) : html`<li class="row"><div class="main">${empty(ctx.tr("Nothing yet"))}</div></li>`) : skeleton(2)}</ul>`;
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
    (err) => (err.message.startsWith("That one is a question for") ? ctx.tr("That one is a question for {parent}. Ask them first.", { parent: screen.parent }) : err.message),
  );
  if (sent) ctx.toast(fill(ctx.tr("Sent to {name}"), { name: screen.grandparent.word }));
}

export default {
  id: "kids",
  label: "Kids",
  async load(ctx) {
    const members = ctx.data?.members ?? (await ctx.api(`/v1/families/${ctx.familyId}/dashboard`)).members;
    const kids = members.filter((m) => m.role === "child");
    const kid = kids.find((k) => k.id === state.kidId) ?? kids[0];
    if (!kid) return { screen: null };
    state.kidId = kid.id;
    const screen = await ctx.api(base(ctx, kid.id)).catch(() => null);
    if (screen) loadCards(ctx, kid);
    if (screen?.grandparent) watchPlay(ctx, kid);
    return { screen };
  },
  render(ctx) {
    familyTheme = ctx.prefs().themes?.kids ?? familyTheme;
    const kid = current(ctx);
    const screen = screenOf(ctx);
    if (!kid) return html`<div class="card">${empty(ctx.tr("Nothing yet"))}</div>`;
    if (!screen) return html`<div class="card kids"><ul class="rows">${skeleton(4)}</ul></div>`;
    const mode = screen.mode;
    const g = screen.grandparent;
    return html`
      <div class="kids kids-${mode} kids-theme-${themeOf(kid.id)}">
        ${switcher(ctx, kid)}
        ${hero(ctx, kid, screen)}
        ${g ? section("💌", fill(ctx.tr("Talk with {name}"), { name: g.word }), html`${inbox(ctx, screen)}${talk(ctx, screen, mode)}`) : ""}
        ${g ? playCard(ctx, screen) : ""}
        ${g ? questionCards(ctx, screen) : ""}
        ${mode === "little" ? "" : section("🌟", ctx.tr("My day"), tasks(ctx, screen, mode))}
        ${mode === "little" || !g ? "" : section("🗣️", ctx.tr("Word of the day"), word(ctx, screen))}
        ${mode === "little" || !g ? "" : section("🧩", ctx.tr("Riddle"), riddle(ctx, screen))}
        ${g ? section("📖", fill(ctx.tr("When {name} was little"), { name: g.word }), cardRows(ctx, screen)) : ""}
      </div>`;
  },
  forms: {
    write: (ctx, data, form) => {
      const text = String(data.get("text") ?? "");
      form.reset();
      return sendText(ctx, text, false);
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
      if (result?.earned) earn(ctx);
      else ctx.render();
    },
  },
  actions: {
    ...playActions,
    ...questionActions,
    theme(ctx, d) {
      const kid = current(ctx);
      if (!kid || !THEMES[d.theme]) return;
      localStorage.setItem(themeKey(kid.id), d.theme);
      ctx.render();
    },
    pick(ctx, d) {
      state.kidId = Number(d.id);
      state.answer = null;
      delete ctx.extra.kids;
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
    async mic(ctx) {
      const screen = screenOf(ctx);
      if (state.busy.has("mic")) return;
      state.busy.add("mic");
      ctx.render();
      const text = await hear(screen.child.language, `${base(ctx, screen.child.id)}/hear`).catch(() => null);
      state.busy.delete("mic");
      ctx.render();
      if (!text) return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
      sendText(ctx, text, false);
    },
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
