import { html, istStamp, join, toast } from "../lib.js";
import { speak } from "../talk.js";
import { empty } from "./ui.js";
import { canRecord, clock, record } from "../recorder.js";

const voice = { live: null, clip: null };
const VOICE_ONLY = "🎤";
const CLIP_KINDS = [["medicine_time", "Medicine time"], ["good_morning", "Good morning"]];

const newestFirst = (rows) => [...rows].sort((a, b) => String(b.created_at_ist).localeCompare(String(a.created_at_ist)));

function cardRow(ctx, p, reply) {
  const shown = p.text && p.text !== p.original_text ? p.text : null;
  const words = p.original_text === VOICE_ONLY ? ctx.tr("Voice message") : shown ?? p.original_text;
  const original = shown && p.original_text !== VOICE_ONLY ? html`<small class="muted">${p.original_text}</small>` : "";
  const hear = p.audio_seconds && p.original_text !== VOICE_ONLY ? html`<button class="btn sm" data-action="hear-postcard" data-text="${shown ?? p.original_text}" data-lang="${shown ? p.target_language : p.original_language}">🔊 ${ctx.tr("Hear in my language")}</button>` : "";
  const player = p.audio_seconds ? html`<audio controls preload="none" src="/v1/families/${ctx.familyId}/postcards/${p.id}/audio"></audio>${hear}` : "";
  const when = p.created_at_ist ? istStamp(p.created_at_ist) : "";
  const answer = reply ? html`<div class="side"><button class="btn sm primary" data-action="reply-to" data-to="${p.from_member_id}">↩ ${ctx.tr("Reply")}</button></div>` : "";
  return html`<li class="row postcard-row"><div class="main"><strong>${p.audio_seconds ? "🎙️ " : ""}${reply ? p.from : `${p.from} → ${p.to}`}${p.about ? ` · 🌟 ${p.about}` : ""}</strong><span>${words}</span>${original}<small class="muted">${when}</small>${player}</div>${answer}</li>`;
}

function inbox(ctx, rows) {
  const elders = new Set(ctx.members("elder").map((m) => m.id));
  const mine = newestFirst(rows.filter((p) => elders.has(p.from_member_id)));
  return html`<div class="card tint-card-amber"><h2>📬 ${ctx.tr("From {elder}")} <small>${mine.length || ""}</small></h2>
    ${mine.length ? html`<ul class="rows">${join(mine.map((p) => cardRow(ctx, p, true)))}</ul>` : empty(ctx.tr("No messages from {elder} yet. When she asks {assistant} to tell you something, it shows up here."))}</div>`;
}

function sent(ctx, rows) {
  const elders = new Set(ctx.members("elder").map((m) => m.id));
  const ours = newestFirst(rows.filter((p) => !elders.has(p.from_member_id)));
  return html`<div class="card"><h2>📮 ${ctx.tr("Sent by the family")}</h2>${ours.length ? html`<ul class="rows">${join(ours.map((p) => cardRow(ctx, p, false)))}</ul>` : empty(ctx.tr("No voice postcards yet."))}</div>`;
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

function sendCard(ctx) {
  const people = ctx.members("me", "adult", "elder", "child");
  const to = ctx.replyTo ?? ctx.members("elder")[0]?.id;
  return html`<div class="card" id="send-postcard"><h2>✉️ ${ctx.tr("Send a voice postcard")} <small>${ctx.tr("Type it, record it, or both. {elder} hears it on her page")}</small></h2>
    ${people.length < 2 ? html`<p class="muted">${ctx.tr("Add {elder} under Family first, then send her a postcard.")}</p>` : html`<form class="form" data-form="postcard">
      <label class="field">${ctx.tr("From")}<select name="from">${join(people.map((m) => html`<option value="${m.id}" ${m.id === ctx.owner()?.id ? "selected" : ""}>${m.name}</option>`))}</select></label>
      <label class="field">${ctx.tr("To")}<select name="to">${join(ctx.members("elder", "me", "adult").map((m) => html`<option value="${m.id}" ${m.id === to ? "selected" : ""}>${m.form_of_address || m.name}</option>`))}</select></label>
      <label class="field full">${ctx.tr("Message")}<input name="text" placeholder="${ctx.tr("Paati, I won the quiz today!")}"></label>
      ${voiceButton(ctx)}
      <div class="actions"><button class="btn primary">${ctx.tr("Send")}</button></div>
    </form>`}</div>`;
}

function milestoneCard(ctx) {
  const kids = ctx.members("child");
  if (!kids.length) return "";
  return html`<div class="card"><h2>🌟 ${ctx.tr("Share a milestone")} <small>${ctx.tr("{elder} hears it on her page and on her next call")}</small></h2>
    <form class="form" data-form="milestone">
      <label class="field">${ctx.tr("About")}<select name="child">${join(kids.map((m) => html`<option value="${m.id}">${m.name}</option>`))}</select></label>
      <label class="field">${ctx.tr("To")}<select name="to">${join(ctx.members("elder").map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
      <label class="field full">${ctx.tr("What happened?")}<input name="text" placeholder="${ctx.tr("Took her first steps today!")}"></label>
      <div class="actions"><button class="btn primary">${ctx.tr("Send")}</button></div>
    </form></div>`;
}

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

const list = (v) => (Array.isArray(v) ? v : v?.items ?? v?.postcards ?? []);

export default {
  id: "messages",
  label: "Messages",
  load: async (ctx) => ({ postcards: list(await ctx.api(`/v1/families/${ctx.familyId}/postcards`).catch(() => [])) }),
  render(ctx) {
    const rows = ctx.extra.messages?.postcards ?? [];
    return html`
      <div class="cols">
        <div class="grid">${inbox(ctx, rows)}${sendCard(ctx)}</div>
        <div class="grid">${milestoneCard(ctx)}${clipsCard(ctx)}${sent(ctx, rows)}</div>
      </div>`;
  },
  actions: {
    "reply-to"(ctx, d) {
      ctx.replyTo = Number(d.to);
      ctx.render();
      const box = document.querySelector("#send-postcard");
      box?.scrollIntoView({ behavior: "smooth", block: "center" });
      box?.querySelector('[name="text"]')?.focus();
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
  },
  forms: {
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
        ctx.replyTo = null;
        form.reset();
        delete ctx.extra.messages;
      }, ctx.tr(clip ? "Voice message sent." : "Postcard sent."));
    },
  },
};
