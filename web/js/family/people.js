import { html, join, toast } from "../lib.js";
import { speak } from "../talk.js";
import { empty } from "./ui.js";
import { canRecord, clock, record } from "../recorder.js";
import { memberActions, memberForms, membersCard } from "./members.js";
import { favouriteActions, favouriteForms, favouritesCard } from "./favourites.js";

const STORY_LABEL = { bedtime: "🌙 Bedtime story", story: "📖 Story", memory: "🕰️ Memory", recipe: "🍲 Recipe" };
const JOY_LABEL = { riddle: "🧩 riddles", memory: "🕰️ memories", recipe: "🍲 recipes", news: "📰 the news", song: "🎵 songs", game: "🎲 games opened", tictactoe: "⭕ X-O wins", sudoku: "🔢 sudoku solved", crossword: "📰 crosswords solved", garden: "🌼 jasmine gardens picked", favourite: "🎵 favourites played", bills: "🧾 bill updates" };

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

const voice = { live: null, clip: null };
const VOICE_ONLY = "🎤";

function postcardRow(ctx, p) {
  const shown = p.text && p.text !== p.original_text ? p.text : null;
  const words = p.original_text === VOICE_ONLY ? ctx.tr("Voice message") : `${p.original_text}${shown ? ` · ${shown}` : ""}`;
  const hear = p.audio_seconds && p.original_text !== VOICE_ONLY ? html`<button class="btn sm" data-action="hear-postcard" data-text="${shown ?? p.original_text}" data-lang="${shown ? p.target_language : p.original_language}">🔊 ${ctx.tr("Hear in my language")}</button>` : "";
  const player = p.audio_seconds ? html`<audio controls preload="none" src="/v1/families/${ctx.familyId}/postcards/${p.id}/audio"></audio>${hear}` : "";
  return html`<li class="row postcard-row"><div class="main"><strong>${p.audio_seconds ? "🎙️ " : ""}${p.from} → ${p.to}</strong><small>${words}${p.original_text === VOICE_ONLY ? "" : ` · ${ctx.tr("translation {status}", { status: ctx.tr(String(p.translation_status).replace("_", " ")) })}`}</small>${player}</div></li>`;
}

function postcards(ctx) {
  const rows = ctx.extra.family?.postcards ?? [];
  if (!rows.length) return empty(ctx.tr("No voice postcards yet."));
  return html`<ul class="rows">${join(rows.map((p) => postcardRow(ctx, p)))}</ul>`;
}

function voiceButton(ctx) {
  if (!canRecord()) return "";
  return html`<div class="voice-rec full"><button type="button" class="btn" data-action="voice-rec">🎙️ ${ctx.tr("Record a voice message")}</button><span class="muted voice-state"></span></div>`;
}

function showVoice(ctx, form) {
  const button = form.querySelector('[data-action="voice-rec"]');
  const label = form.querySelector(".voice-state");
  if (!button) return;
  button.textContent = voice.live ? `⏹ ${ctx.tr("Stop")}` : `🎙️ ${ctx.tr(voice.clip ? "Record again" : "Record a voice message")}`;
  button.classList.toggle("danger", Boolean(voice.live));
  if (!voice.live) label.textContent = voice.clip ? ctx.tr("Recorded {time}. It goes with the postcard.", { time: clock(voice.clip.seconds) }) : "";
}

function stories(ctx) {
  const rows = ctx.extra.family?.stories ?? [];
  if (!rows.length) return empty(ctx.tr("No stories yet. {elder} can tell one on her evening call."));
  return html`<ul class="rows">${join(rows.map((s) => html`<li class="row"><div class="main"><strong>${ctx.tr(STORY_LABEL[s.kind] ?? STORY_LABEL.story)}${s.for_child ? ` ${ctx.tr("for {name}", { name: s.for_child })}` : ""}${s.question ? html` <span class="muted">· ${s.question}</span>` : ""}</strong><small>${s.text}${s.translated_text ? ` · ${s.translated_text}` : ""}</small></div><div class="side"><button class="btn sm" data-action="play" data-text="${s.text}">▶ ${ctx.tr("Play")}</button></div></li>`))}</ul>`;
}

const list = (v) => (Array.isArray(v) ? v : v?.items ?? v?.postcards ?? v?.stories ?? []);

const CLIP_KINDS = [["medicine_time", "Medicine time"], ["good_morning", "Good morning"]];

function clipsCard(ctx) {
  if (!ctx.members("elder").length) return "";
  const voices = [...ctx.members("child"), ...ctx.members("me", "adult")];
  const clips = ctx.data.clips ?? [];
  return html`<div class="card"><h2>💬 ${ctx.tr("Grandkids' messages for her calls")} <small>${ctx.tr("{elder} hears one at the start of her medicine calls")}</small></h2>
    ${clips.length ? html`<ul class="rows">${join(clips.map((c) => html`<li class="row"><div class="main"><strong>${c.by ?? ""}</strong><small>${c.text}</small></div></li>`))}</ul>` : ""}
    <form class="form" data-form="clip-add">
      <label class="field">${ctx.tr("From")}<select name="from">${join(voices.map((m) => html`<option value="${m.id}">${m.name}</option>`))}</select></label>
      <label class="field">${ctx.tr("When")}<select name="purpose">${join(CLIP_KINDS.map(([k, label]) => html`<option value="${k}">${ctx.tr(label)}</option>`))}</select></label>
      <label class="field full">${ctx.tr("Message")}<input name="text" maxlength="200" required placeholder="${ctx.tr("Paati, medicine time! Love you!")}"></label>
      <div class="actions"><button class="btn primary">${ctx.tr("Save")}</button></div>
    </form></div>`;
}

export default {
  id: "family",
  label: "Family",
  load: async (ctx) => ({
    postcards: list(await ctx.api(`/v1/families/${ctx.familyId}/postcards`).catch(() => [])),
    stories: list(await ctx.api(`/v1/families/${ctx.familyId}/stories`).catch(() => [])),
  }),
  render(ctx) {
    const people = ctx.members("me", "adult", "elder", "child");
    const kids = ctx.members("child");
    return html`
      <div class="cols">
        <div class="grid">
          ${membersCard(ctx)}
          ${clipsCard(ctx)}
          ${joysCard(ctx)}
          ${favouritesCard(ctx)}
          <div class="card"><h2>${ctx.tr("Stories, memories & recipes")} <small>${ctx.tr("Paati's voice, for the family")}</small></h2>${stories(ctx)}</div>
        </div>
        <div class="grid">
          <div class="card"><h2>${ctx.tr("Send a voice postcard")} <small>${ctx.tr("Type it, record it, or both. {elder} hears it on her page")}</small></h2>
            ${people.length < 2 ? html`<p class="muted">${ctx.tr("Add {elder} under Family first, then send her a postcard.")}</p>` : html`<form class="form" data-form="postcard">
              <label class="field">${ctx.tr("From")}<select name="from">${join(people.map((m) => html`<option value="${m.id}" ${m.id === ctx.owner()?.id ? "selected" : ""}>${m.name}</option>`))}</select></label>
              <label class="field">${ctx.tr("To")}<select name="to">${join(ctx.members("elder", "me", "adult").map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
              <label class="field full">${ctx.tr("Message")}<input name="text" placeholder="${ctx.tr("Paati, I won the quiz today!")}"></label>
              ${voiceButton(ctx)}
              <div class="actions"><button class="btn primary">${ctx.tr("Send")}</button></div>
            </form>`}
          </div>
          ${kids.length ? html`<div class="card"><h2>🌟 ${ctx.tr("Share a milestone")} <small>${ctx.tr("{elder} hears it on her page and on her next call")}</small></h2>
            <form class="form" data-form="milestone">
              <label class="field">${ctx.tr("About")}<select name="child">${join(kids.map((m) => html`<option value="${m.id}">${m.name}</option>`))}</select></label>
              <label class="field">${ctx.tr("To")}<select name="to">${join(ctx.members("elder").map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
              <label class="field full">${ctx.tr("What happened?")}<input name="text" placeholder="${ctx.tr("Took her first steps today!")}"></label>
              <div class="actions"><button class="btn primary">${ctx.tr("Send")}</button></div>
            </form>
          </div>` : ""}
          <div class="card"><h2>${ctx.tr("Postcards")}</h2>${postcards(ctx)}</div>
        </div>
      </div>`;
  },
  actions: {
    ...memberActions,
    ...favouriteActions,
    status(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}`, { method: "PATCH", body: { status: d.status, paused_until: null } }), ctx.tr(d.status === "paused" ? "Calls paused." : "Calls resumed."));
    },
    async "voice-rec"(ctx, d, button) {
      const form = button.closest("form");
      form.dataset.dirty = "1";
      if (voice.live) {
        voice.clip = await voice.live.stop();
        voice.live = null;
        return showVoice(ctx, form);
      }
      try {
        voice.clip = null;
        voice.live = await record((s) => {
          form.querySelector(".voice-state").textContent = ctx.tr("Recording {time}", { time: clock(s) });
        });
      } catch (_) {
        toast(ctx.tr("Allow the microphone to record."));
      }
      showVoice(ctx, form);
    },
    "hear-postcard"(ctx, d) {
      const me = ctx.owner() ?? ctx.members("adult")[0];
      speak(d.text, d.lang, me && `/v1/families/${ctx.familyId}/members/${me.id}/speak`);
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
    milestone(ctx, f, form) {
      const text = (f.get("text") ?? "").trim();
      if (!text) return form.querySelector('[name="text"]').focus();
      const body = { from_member_id: ctx.owner().id, to_member_id: Number(f.get("to")), about_child_id: Number(f.get("child")), text };
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/milestones`, { method: "POST", body });
        form.reset();
      }, ctx.tr("Milestone shared."));
    },
    "clip-add"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/clips`, { method: "POST", body: { recorded_by_id: Number(f.get("from")), purpose: f.get("purpose"), text: String(f.get("text")).trim() } });
        form.reset();
      }, ctx.tr("Saved. It plays at the start of her next medicine call."));
    },
    postcard(ctx, f, form) {
      const from = ctx.members().find((m) => m.id === Number(f.get("from")));
      if (voice.live) return;
      const text = (f.get("text") ?? "").trim();
      const clip = voice.clip;
      if (!text && !clip) return form.querySelector('[name="text"]').focus();
      if (from.id === Number(f.get("to"))) return ctx.toast(ctx.tr("Pick someone else to send it to."));
      const body = { from_member_id: from.id, to_member_id: Number(f.get("to")), text: text || VOICE_ONLY };
      if (from.role === "child") body.recorded_by_id = ctx.owner().id;
      ctx.run(async () => {
        const card = await ctx.api(`/v1/families/${ctx.familyId}/postcards`, { method: "POST", body });
        if (clip) await ctx.api(`/v1/families/${ctx.familyId}/postcards/${card.id}/audio`, { method: "PUT", body: { audio: clip.audio, seconds: clip.seconds } });
        voice.clip = null;
        form.reset();
      }, ctx.tr(clip ? "Voice message sent." : "Postcard sent."));
    },
  },
};
