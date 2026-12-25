import { html, join, toast } from "../lib.js";
import { empty } from "./ui.js";
import { canRecord, clock, record } from "../recorder.js";
import { memberActions, memberForms, membersCard } from "./members.js";
import { favouriteActions, favouriteForms, favouritesCard } from "./favourites.js";

const STORY_LABEL = { bedtime: "🌙 Bedtime story", story: "📖 Story", memory: "🕰️ Memory", recipe: "🍲 Recipe" };
const JOY_LABEL = { riddle: "🧩 riddles", memory: "🕰️ memories", recipe: "🍲 recipes", news: "📰 the news", song: "🎵 songs", game: "🎲 games opened", tictactoe: "⭕ X-O wins", sudoku: "🔢 sudoku solved", crossword: "📰 crosswords solved", garden: "🌼 jasmine gardens picked", favourite: "🎵 favourites played" };

function joysCard(ctx) {
  const rows = ctx.data?.joys ?? [];
  const elders = ctx.members("elder");
  const lines = rows.map((r) => {
    const who = elders.find((m) => m.id === r.elder_id);
    const bits = Object.entries(r.activities).map(([k, n]) => `${JOY_LABEL[k] ?? k} ×${n}`);
    return html`<li class="row"><div class="main"><strong>${who ? who.form_of_address || who.name : "Parent"}</strong><small>${bits.join(" · ")}</small></div></li>`;
  });
  return html`<div class="card"><h2>✨ What they enjoyed this week <small>Only when they asked for it</small></h2>${lines.length ? html`<ul class="rows">${join(lines)}</ul>` : empty("Nothing yet. Amma can ask her helper for a riddle, a song, the news, or to tell a memory or recipe.")}</div>`;
}

const voice = { live: null, clip: null };
const VOICE_ONLY = "🎤";

function postcardRow(ctx, p) {
  const words = p.original_text === VOICE_ONLY ? "Voice message" : `${p.original_text}${p.translated_text ? ` · ${p.translated_text}` : ""}`;
  const player = p.audio_seconds ? html`<audio controls preload="none" src="/v1/families/${ctx.familyId}/postcards/${p.id}/audio"></audio>` : "";
  return html`<li class="row postcard-row"><div class="main"><strong>${p.audio_seconds ? "🎙️ " : ""}${p.from} → ${p.to}</strong><small>${words}${p.original_text === VOICE_ONLY ? "" : ` · translation ${String(p.translation_status).replace("_", " ")}`}</small>${player}</div></li>`;
}

function postcards(ctx) {
  const rows = ctx.extra.people?.postcards ?? [];
  if (!rows.length) return empty("No voice postcards yet.");
  return html`<ul class="rows">${join(rows.map((p) => postcardRow(ctx, p)))}</ul>`;
}

function voiceButton() {
  if (!canRecord()) return "";
  return html`<div class="voice-rec full"><button type="button" class="btn" data-action="voice-rec">🎙️ Record a voice message</button><span class="muted voice-state"></span></div>`;
}

function showVoice(form) {
  const button = form.querySelector('[data-action="voice-rec"]');
  const label = form.querySelector(".voice-state");
  if (!button) return;
  button.textContent = voice.live ? "⏹ Stop" : voice.clip ? "🎙️ Record again" : "🎙️ Record a voice message";
  button.classList.toggle("danger", Boolean(voice.live));
  if (!voice.live) label.textContent = voice.clip ? `Recorded ${clock(voice.clip.seconds)}. It goes with the postcard.` : "";
}

function stories(ctx) {
  const rows = ctx.extra.people?.stories ?? [];
  if (!rows.length) return empty("No stories yet. Amma can tell one on her evening call.");
  return html`<ul class="rows">${join(rows.map((s) => html`<li class="row"><div class="main"><strong>${STORY_LABEL[s.kind] ?? STORY_LABEL.story}${s.for_child ? ` for ${s.for_child}` : ""}${s.question ? html` <span class="muted">· ${s.question}</span>` : ""}</strong><small>${s.text}${s.translated_text ? ` · ${s.translated_text}` : ""}</small></div><div class="side"><button class="btn sm" data-action="play" data-text="${s.text}">▶ Play</button></div></li>`))}</ul>`;
}

const list = (v) => (Array.isArray(v) ? v : v?.items ?? v?.postcards ?? v?.stories ?? []);

export default {
  id: "family",
  label: "Family",
  load: async (ctx) => ({
    postcards: list(await ctx.api(`/v1/families/${ctx.familyId}/postcards`).catch(() => [])),
    stories: list(await ctx.api(`/v1/families/${ctx.familyId}/stories`).catch(() => [])),
  }),
  render(ctx) {
    const people = ctx.members("me", "adult", "elder", "child");
    return html`
      <div class="cols">
        <div class="grid">
          ${membersCard(ctx)}
          ${joysCard(ctx)}
          ${favouritesCard(ctx)}
          <div class="card"><h2>Stories, memories &amp; recipes <small>Paati's voice, for the family</small></h2>${stories(ctx)}</div>
        </div>
        <div class="grid">
          <div class="card"><h2>Send a voice postcard <small>Type it, record it, or both. Amma hears it on her page</small></h2>
            <form class="form" data-form="postcard">
              <label class="field">From<select name="from">${join(people.map((m) => html`<option value="${m.id}">${m.name}</option>`))}</select></label>
              <label class="field">To<select name="to">${join(ctx.members("me", "adult", "elder").map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
              <label class="field full">Message<input name="text" placeholder="Paati, I won the quiz today!"></label>
              ${voiceButton()}
              <div class="actions"><button class="btn primary">Send</button></div>
            </form>
          </div>
          <div class="card"><h2>Postcards</h2>${postcards(ctx)}</div>
        </div>
      </div>`;
  },
  actions: {
    ...memberActions,
    ...favouriteActions,
    status(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}`, { method: "PATCH", body: { status: d.status, paused_until: null } }), d.status === "paused" ? "Calls paused." : "Calls resumed.");
    },
    async "voice-rec"(ctx, d, button) {
      const form = button.closest("form");
      form.dataset.dirty = "1";
      if (voice.live) {
        voice.clip = await voice.live.stop();
        voice.live = null;
        return showVoice(form);
      }
      try {
        voice.clip = null;
        voice.live = await record((s) => {
          form.querySelector(".voice-state").textContent = `Recording ${clock(s)}`;
        });
      } catch (_) {
        toast("Allow the microphone to record.");
      }
      showVoice(form);
    },
    play(ctx, d) {
      if (!("speechSynthesis" in window)) return;
      speechSynthesis.cancel();
      speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance(d.text), { rate: 0.9 }));
    },
  },
  forms: {
    ...memberForms,
    ...favouriteForms,
    postcard(ctx, f, form) {
      const from = ctx.members().find((m) => m.id === Number(f.get("from")));
      if (voice.live) return;
      const text = (f.get("text") ?? "").trim();
      const clip = voice.clip;
      if (!text && !clip) return form.querySelector('[name="text"]').focus();
      const body = { from_member_id: from.id, to_member_id: Number(f.get("to")), text: text || VOICE_ONLY };
      if (from.role === "child") body.recorded_by_id = ctx.owner().id;
      ctx.run(async () => {
        const card = await ctx.api(`/v1/families/${ctx.familyId}/postcards`, { method: "POST", body });
        if (clip) await ctx.api(`/v1/families/${ctx.familyId}/postcards/${card.id}/audio`, { method: "PUT", body: { audio: clip.audio, seconds: clip.seconds } });
        voice.clip = null;
        form.reset();
      }, clip ? "Voice message sent." : "Postcard sent.");
    },
  },
};
