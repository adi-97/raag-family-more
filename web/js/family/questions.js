import { blobUrl, html, join } from "../lib.js";

const POLL_MS = 15000;
const state = { asked: new Map(), stories: new Map(), loaded: new Set(), busy: false, playing: null };

const base = (ctx, id) => `/v1/families/${ctx.familyId}/kids/${id}`;
const STATUS = { waiting: "Waiting", asked: "Asked", answered: "Answered", skipped: "Skipped" };

async function load(ctx, kidId) {
  try {
    const [asked, stories] = await Promise.all([ctx.api(`${base(ctx, kidId)}/questions`), ctx.api(`${base(ctx, kidId)}/stories`)]);
    const changed = JSON.stringify([state.asked.get(kidId), state.stories.get(kidId)]) !== JSON.stringify([asked, stories]);
    state.asked.set(kidId, asked);
    state.stories.set(kidId, stories);
    if (changed && ctx.tab?.id === "kids" && !document.querySelector(".kq-input:focus")) ctx.render();
  } catch {
    return;
  }
}

function watch(ctx, kidId) {
  if (state.loaded.has(kidId)) return;
  state.loaded.add(kidId);
  load(ctx, kidId);
  setInterval(() => {
    if (!document.hidden && ctx.tab?.id === "kids" && state.kidOf === kidId) load(ctx, kidId);
  }, POLL_MS);
}

function questionRow(ctx, screen, q) {
  const answer = q.answer_translated || q.answer;
  const language = q.answer_translated ? screen.child.language : screen.grandparent.language;
  return html`<li class="kq-item">
    <div class="kq-q"><span>${q.text}</span><span class="kq-status ${q.status}">${ctx.tr(STATUS[q.status] ?? q.status)}</span></div>
    ${q.status === "answered" && answer ? html`<p class="kq-answer">${answer}</p><div class="kq-side"><button class="btn sm kid-say" data-action="say" data-text="${answer}" data-lang="${language}" aria-label="${ctx.tr("Read aloud")}">🔊</button></div>` : ""}
    ${q.status === "waiting" ? html`<div class="kq-side"><small>${ctx.tr("{name} will hear it on the next call.", { name: screen.grandparent.word })}</small><button class="btn sm" data-action="kq-delete" data-id="${q.id}">${ctx.tr("Delete")}</button></div>` : ""}
  </li>`;
}

function askCard(ctx, screen) {
  const data = state.asked.get(screen.child.id);
  const name = screen.grandparent.word;
  return html`<section class="kids-sec kq-card"><h3>${ctx.tr("Ask {name} a question", { name })}</h3>
    ${data?.starters?.length ? html`<p class="kq-hint">${ctx.tr("Not sure what to ask? Tap an idea.")}</p><div class="kq-starters">${join(data.starters.map((s) => html`<button type="button" class="kq-chip" data-action="kq-starter" data-text="${s}">${s}</button>`))}</div>` : ""}
    <div class="kq-ask"><input class="kq-input" maxlength="200" placeholder="${ctx.tr("Type your question…")}" aria-label="${ctx.tr("Type your question…")}"><button type="button" class="btn primary" data-action="kq-ask">${ctx.tr("Ask")}</button></div>
    <ul class="kq-list">${data?.questions?.length ? join(data.questions.map((q) => questionRow(ctx, screen, q))) : html`<li class="empty">${ctx.tr("No questions yet.")}</li>`}</ul>
  </section>`;
}

function storyRow(ctx, screen, s) {
  const shown = s.translated_text || s.text;
  return html`<li class="kq-story">
    ${s.has_audio ? html`<button class="kq-play ${s.played ? "" : "new"}" data-action="kq-play" data-id="${s.id}" aria-label="${ctx.tr("Play")}">${state.playing === s.id ? "⏸️" : "▶️"}</button>` : html`<span class="kq-play" aria-hidden="true">📖</span>`}
    <div>
      ${s.question ? html`<small>${s.question}</small>` : ""}
      ${shown && shown !== "🎙️" ? html`<p>${shown}</p>` : ""}
      ${s.played ? "" : html`<small>${ctx.tr("New")}</small>`}
      ${shown && shown !== "🎙️" ? html`<div class="kq-side"><button class="btn sm kid-say" data-action="say" data-text="${shown}" data-lang="${s.translated_text ? screen.child.language : screen.grandparent.language}" aria-label="${ctx.tr("Read aloud")}">🔊</button></div>` : ""}
    </div>
  </li>`;
}

function storiesCard(ctx, screen) {
  const rows = state.stories.get(screen.child.id);
  const name = screen.grandparent.word;
  return html`<section class="kids-sec kq-card"><h3>${ctx.tr("{name}'s stories", { name })}</h3>
    <ul class="kq-stories">${rows?.length ? join(rows.map((s) => storyRow(ctx, screen, s))) : html`<li class="empty">${ctx.tr("{name} has not recorded a story yet.", { name })}</li>`}</ul>
  </section>`;
}

export function questionCards(ctx, screen) {
  state.kidOf = screen.child.id;
  watch(ctx, screen.child.id);
  return html`${askCard(ctx, screen)}${storiesCard(ctx, screen)}`;
}

async function ask(ctx, text) {
  const screen = ctx.extra.kids?.screen;
  const clean = text.trim();
  if (!screen || !clean || state.busy) return;
  state.busy = true;
  try {
    await ctx.api(`${base(ctx, screen.child.id)}/questions`, { method: "POST", body: { text: clean } });
    await load(ctx, screen.child.id);
    ctx.render();
  } catch (err) {
    ctx.toast(err.message);
  } finally {
    state.busy = false;
  }
}

function stopAudio() {
  if (state.audio) {
    state.audio.pause();
    URL.revokeObjectURL(state.audio.src);
  }
  state.audio = null;
  state.playing = null;
}

async function play(ctx, id) {
  const screen = ctx.extra.kids?.screen;
  if (!screen) return;
  const same = state.playing === id;
  stopAudio();
  if (same) return ctx.render();
  try {
    const audio = new Audio(await blobUrl(`${base(ctx, screen.child.id)}/stories/${id}/audio`));
    audio.onended = () => {
      stopAudio();
      ctx.render();
    };
    state.audio = audio;
    state.playing = id;
    ctx.render();
    await audio.play();
    await ctx.api(`${base(ctx, screen.child.id)}/stories/${id}/played`, { method: "POST" });
    const row = state.stories.get(screen.child.id)?.find((s) => s.id === id);
    if (row) row.played = true;
  } catch {
    stopAudio();
    ctx.toast(ctx.tr("Could not play the story."));
  }
  ctx.render();
}

export const questionActions = {
  "kq-starter"(ctx, d) {
    const input = document.querySelector(".kq-input");
    if (!input) return;
    input.value = d.text;
    input.focus();
  },
  "kq-ask": (ctx) => ask(ctx, document.querySelector(".kq-input")?.value ?? ""),
  async "kq-delete"(ctx, d) {
    const screen = ctx.extra.kids?.screen;
    if (!screen) return;
    try {
      await ctx.api(`${base(ctx, screen.child.id)}/questions/${d.id}`, { method: "DELETE" });
      await load(ctx, screen.child.id);
      ctx.render();
    } catch (err) {
      ctx.toast(err.message);
    }
  },
  "kq-play": (ctx, d) => play(ctx, Number(d.id)),
};
