import { fill, html, join } from "../lib.js";
import { canHear, hear, speak } from "../talk.js";
import { playActions, playCard, watchPlay } from "./play.js";
import { questionActions, questionCards } from "./questions.js";
import { empty, nameOf } from "./ui.js";

const BURST = 6;
const BURST_MS = 650;
const state = { kidId: null, cards: new Map(), sent: [], answer: null, busy: new Set(), pop: false };

const base = (ctx, id) => `/v1/families/${ctx.familyId}/kids/${id}`;
const kidsOf = (ctx) => ctx.members("child");
const current = (ctx) => kidsOf(ctx).find((k) => k.id === state.kidId) ?? kidsOf(ctx)[0];
const screenOf = (ctx) => ctx.extra.kids?.screen;
const voice = (ctx, id) => `/v1/families/${ctx.familyId}/members/${id}/speak`;
const THEMES = {
  space: { icon: "🚀", star: "⭐", streak: "🪐", label: "kidSpace" },
  sports: { icon: "⚽", star: "🏆", streak: "🔥", label: "kidSports" },
  chalk: { icon: "🖍️", star: "✏️", streak: "📚", label: "kidChalk" },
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

async function optimistic(ctx, key, apply, send, undo) {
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
    ctx.toast(err.message);
  } finally {
    state.busy.delete(key);
  }
}

function skeleton(n = 2) {
  return html`${join(Array.from({ length: n }, () => html`<li class="row skel"><div class="main"><span class="bar"></span><span class="bar short"></span></div></li>`))}`;
}

function switcher(ctx, kid) {
  const theme = themeOf(kid.id);
  return html`<div class="kids-switch" role="tablist">${join(kidsOf(ctx).map((k) => html`<button class="kid-pick ${k.id === kid.id ? "on" : ""}" role="tab" data-action="pick" data-id="${k.id}">${k.name}</button>`))}
    <span class="kid-themes">${join(Object.entries(THEMES).map(([name, t]) => html`<button class="kid-theme ${name === theme ? "on" : ""}" data-action="theme" data-theme="${name}" aria-pressed="${name === theme}">${t.icon} ${ctx.t[t.label]}</button>`))}</span></div>`;
}

function stats(screen) {
  const t = THEMES[themeOf(screen.child.id)];
  return html`<div class="row kids-stats"><div class="main"><span class="stat ${state.pop ? "pop" : ""}">${t.star} <b>${screen.stars_week}</b></span><span class="stat">${t.streak} <b>${screen.streak}</b></span></div></div>`;
}

function listen(ctx, screen, text, language, label = "🔊") {
  return html`<button class="btn sm kid-say" data-action="say" data-text="${text}" data-lang="${language}" aria-label="${ctx.t.kidHear}">${label}</button>`;
}

function inbox(ctx, screen) {
  const g = screen.grandparent;
  const rows = [
    ...screen.postcards.map((p) => ({ key: `p${p.id}`, text: p.text, lang: screen.child.language })),
    ...screen.stories.map((s) => ({ key: `s${s.id}`, text: s.translated_text || s.text, lang: s.translated_text ? ctx.lang : s.language })),
  ];
  return html`
    <ul class="rows">
      ${rows.length ? join(rows.map((r) => html`<li class="row"><div class="main"><span class="text">${r.text}</span></div><div class="side">${listen(ctx, screen, r.text, r.lang)}</div></li>`)) : html`<li class="row"><div class="main">${empty(fill(ctx.t.kidNone, { name: g.word }))}</div></li>`}
      ${join(state.sent.filter((s) => s.kid === screen.child.id).map((s) => html`<li class="row mine ${s.failed ? "failed" : ""}"><div class="main"><span class="text">${s.text}</span></div><div class="side">✓</div></li>`))}
    </ul>`;
}

function talk(ctx, screen, mode) {
  const g = screen.grandparent;
  return html`
    <ul class="rows">
      <li class="row"><div class="main">
        <form class="update" data-form="write">
          <input name="text" maxlength="500" placeholder="${fill(ctx.t.kidWrite, { name: g.word })}" aria-label="${fill(ctx.t.kidWrite, { name: g.word })}" autocomplete="off">
          <button class="btn primary">${ctx.t.send}</button>
          ${mode === "little" ? "" : html`<button type="button" class="btn" data-action="send-riddle">🧩</button>`}
        </form>
      </div></li>
      <li class="row"><div class="main">
        <button class="mic-big ${state.busy.has("mic") ? "live" : ""}" data-action="mic" ${canHear() ? "" : "disabled"} aria-label="${ctx.t.mic}">🎙️</button>
      </div><div class="side"><button class="btn" data-action="call-request">📞 ${fill(ctx.t.kidCall, { name: g.word })}</button></div></li>
    </ul>`;
}

function tasks(ctx, screen, mode) {
  const rows = screen.tasks;
  return html`
    <ul class="rows">
      ${rows.length ? join(rows.map((t) => html`<li class="row task ${t.done ? "done" : ""}"><div class="main"><strong>${t.title}</strong></div><div class="side"><button class="tick ${t.done ? "on" : ""}" data-action="done" data-id="${t.reminder_id}" aria-pressed="${t.done}" aria-label="${t.title}" ${t.done ? "disabled" : ""}>✓</button></div></li>`)) : html`<li class="row"><div class="main">${empty(ctx.t.nothingYet)}</div></li>`}
      ${mode === "teen" ? html`<li class="row"><div class="main"><form class="update" data-form="add-task"><input name="title" maxlength="120" placeholder="${ctx.t.kidAddTask}" aria-label="${ctx.t.kidAddTask}" autocomplete="off" required><input type="time" name="at" value="17:00" aria-label="${ctx.t.kidTime}"><button class="btn primary">＋</button></form></div></li>` : ""}
    </ul>`;
}

function word(ctx, screen) {
  const w = screen.word;
  if (!w) return "";
  return html`
    <ul class="rows">
      <li class="row word ${w.done ? "done" : ""}"><div class="main"><strong class="big-word">${w.word}</strong><small>${w.meaning}</small></div>
        <div class="side">${listen(ctx, screen, w.word, w.language)}<button class="btn primary ${state.busy.has("word") ? "busy" : ""}" data-action="say-word" ${canHear() && !w.done ? "" : "disabled"}>🎙️ ${ctx.t.kidSayIt}</button></div></li>
    </ul>`;
}

function riddle(ctx, screen) {
  const r = screen.riddle;
  return html`
    <ul class="rows">
      <li class="row ${r.done ? "done" : ""}"><div class="main"><span class="text">${r.question}</span>${state.answer ? html`<small class="${state.answer.correct ? "good" : ""}">${state.answer.correct ? ctx.t.kidRight : state.answer.answer ?? ctx.t.kidTry}${state.answer.correct && state.answer.answer ? ` · ${state.answer.answer}` : ""}</small>` : ""}</div>
        <div class="side">${listen(ctx, screen, r.question, r.language)}</div></li>
      ${r.done ? "" : html`<li class="row"><div class="main"><form class="update" data-form="riddle"><input name="text" maxlength="200" placeholder="${ctx.t.kidAnswer}" aria-label="${ctx.t.kidAnswer}" autocomplete="off"><button class="btn primary">${ctx.t.send}</button><button type="button" class="btn" data-action="reveal">${ctx.t.kidShow}</button></form></div></li>`}
    </ul>`;
}

function cardRows(ctx, screen) {
  const cards = state.cards.get(screen.child.id);
  return html`<ul class="rows">${cards ? (cards.length ? join(cards.map((c) => html`<li class="row"><div class="main"><span class="text">${c.text}</span></div><div class="side">${listen(ctx, screen, c.text, screen.child.language)}</div></li>`)) : html`<li class="row"><div class="main">${empty(ctx.t.nothingYet)}</div></li>`) : skeleton(2)}</ul>`;
}

function section(title, body) {
  return html`<section class="kids-sec"><h3>${title}</h3>${body}</section>`;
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
  await optimistic(
    ctx,
    "send",
    () => state.sent.push(item),
    () => ctx.api(`${base(ctx, screen.child.id)}/postcards`, { method: "POST", body: { text: clean, riddle } }),
    () => state.sent.splice(state.sent.indexOf(item), 1),
  );
  ctx.toast(fill(ctx.t.kidSent, { name: screen.grandparent.word }));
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
    if (!kid) return html`<div class="card">${empty(ctx.t.nothingYet)}</div>`;
    if (!screen) return html`<div class="card kids"><ul class="rows">${skeleton(4)}</ul></div>`;
    const mode = screen.mode;
    const g = screen.grandparent;
    return html`
      <div class="kids kids-${mode} kids-theme-${themeOf(kid.id)}">
        ${switcher(ctx, kid)}
        ${stats(screen)}
        ${g ? section(fill(ctx.t.kidTalk, { name: g.word }), html`${inbox(ctx, screen)}${talk(ctx, screen, mode)}`) : ""}
        ${g ? playCard(ctx, screen) : ""}
        ${g ? questionCards(ctx, screen) : ""}
        ${mode === "little" ? "" : section(ctx.t.kidDay, tasks(ctx, screen, mode))}
        ${mode === "little" || !g ? "" : section(ctx.t.kidWord, word(ctx, screen))}
        ${mode === "little" || !g ? "" : section(ctx.t.kidRiddle, riddle(ctx, screen))}
        ${g ? section(fill(ctx.t.kidLittle, { name: g.word }), cardRows(ctx, screen)) : ""}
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
        ctx.toast(fill(ctx.t.kidCallSent, { parent: screen.parent, name: screen.grandparent.word }));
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
      if (!text) return ctx.toast(ctx.t.notHeard);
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
        return ctx.toast(ctx.t.notHeard);
      }
      const result = await ctx.api(`${base(ctx, screen.child.id)}/word/check`, { method: "POST", body: { text } }).catch((err) => ctx.toast(err.message));
      if (result?.correct) {
        screen.word.done = true;
        earn(ctx);
        ctx.toast(ctx.t.kidRight);
        ctx.refresh();
      } else {
        ctx.render();
        if (result) ctx.toast(ctx.t.kidTry);
      }
    },
    async reveal(ctx) {
      const screen = screenOf(ctx);
      state.answer = await ctx.api(`${base(ctx, screen.child.id)}/riddle/answer`, { method: "POST", body: { text: "?", reveal: true } }).catch(() => null);
      ctx.render();
    },
  },
};
