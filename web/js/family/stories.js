import { html, join } from "../lib.js";
import { empty } from "./ui.js";
import { favouriteActions, favouriteForms, favouritesCard } from "./favourites.js";

const STORY_LABEL = { bedtime: "🌙 Bedtime story", story: "📖 Story", memory: "🕰️ Memory", recipe: "🍲 Recipe" };
const JOY_LABEL = { riddle: "🧩 riddles", memory: "🕰️ memories", recipe: "🍲 recipes", news: "📰 the news", song: "🎵 songs", game: "🎲 games opened", tictactoe: "⭕ X-O wins", sudoku: "🔢 sudoku solved", crossword: "📰 crosswords solved", garden: "🌼 jasmine gardens picked", favourite: "🎵 favourites played", bills: "🧾 bill updates" };

function storiesCard(ctx) {
  const rows = ctx.extra.stories?.stories ?? [];
  const body = rows.length
    ? html`<ul class="rows">${join(rows.map((s) => html`<li class="row"><div class="main"><strong>${ctx.tr(STORY_LABEL[s.kind] ?? STORY_LABEL.story)}${s.for_child ? ` ${ctx.tr("for {name}", { name: s.for_child })}` : ""}${s.question ? html` <span class="muted">· ${s.question}</span>` : ""}</strong><small>${s.text}${s.translated_text ? ` · ${s.translated_text}` : ""}</small></div><div class="side"><button class="btn sm" data-action="play" data-text="${s.text}">▶ ${ctx.tr("Play")}</button></div></li>`))}</ul>`
    : empty(ctx.tr("No stories yet. {elder} can tell one on her evening call."));
  return html`<div class="card"><h2>📖 ${ctx.tr("Stories, memories & recipes")} <small>${ctx.tr("Paati's voice, for the family")}</small></h2>${body}</div>`;
}

function joysCard(ctx) {
  const rows = ctx.data?.joys ?? [];
  const elders = ctx.members("elder");
  const lines = rows.map((r) => {
    const who = elders.find((m) => m.id === r.elder_id);
    const bits = Object.entries(r.activities).map(([k, n]) => `${JOY_LABEL[k] ? ctx.tr(JOY_LABEL[k]) : k} ×${n}`);
    return html`<li class="row"><div class="main"><strong>${who ? who.form_of_address || who.name : ctx.tr("Parent")}</strong><small>${bits.join(" · ")}</small></div></li>`;
  });
  return html`<div class="card"><h2>✨ ${ctx.tr("What they enjoyed this week")} <small>${ctx.tr("Only when they asked for it")}</small></h2>${lines.length ? html`<ul class="rows">${join(lines)}</ul>` : empty(ctx.tr("Nothing yet. {elder} can ask her helper for a riddle, a song, the news, or to tell a memory or recipe."))}</div>`;
}

const list = (v) => (Array.isArray(v) ? v : v?.items ?? v?.stories ?? []);

export default {
  id: "stories",
  label: "Stories",
  load: async (ctx) => ({ stories: list(await ctx.api(`/v1/families/${ctx.familyId}/stories`).catch(() => [])) }),
  render(ctx) {
    return html`
      <div class="cols">
        <div class="grid">${storiesCard(ctx)}</div>
        <div class="grid">${joysCard(ctx)}${favouritesCard(ctx)}</div>
      </div>`;
  },
  actions: {
    ...favouriteActions,
    play(ctx, d) {
      if (!("speechSynthesis" in window)) return;
      speechSynthesis.cancel();
      speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance(d.text), { rate: 0.9 }));
    },
  },
  forms: { ...favouriteForms },
};
