import { fill, html, istDate, join } from "../lib.js";
import { canHear, hear, setVoiceToken, speak, stopSpeaking } from "../talk.js";
import { callButton, closenessFor, nudgeActions, starterText } from "./nudge.js";
import { collectAnswer, renderPhone } from "./phone.js";
import { agoText, chip, dayText, dualClock, tr } from "./ui.js";

const STATUS = { planned: "warn", queued: "warn", in_progress: "warn", completed: "ok", no_answer: "bad", failed: "bad", cancelled: "mute", unknown: "bad" };
const PURPOSE = { reminders: "Reminders", consent: "Consent", practice: "Practice", emergency_callback: "Safety callback", order_confirm: "Order check", shop_order: "Shop", order_update: "Order update", delivery_followup: "Delivery check" };

const TONE = { saved_shared: "ok", saved_private: "warn", escalated: "bad", dropped: "mute" };
const KEPT = 8;
const voice = { listening: false, log: [] };

function elderCard(ctx, elder) {
  const c = closenessFor(ctx, elder.id);
  const name = elder.form_of_address || elder.name;
  const starter = starterText(ctx, c);
  const consent = elder.consent_status === "given"
    ? html`<span class="chip ok">${ctx.tr("Agreed to calls")}</span>`
    : html`<button class="btn sm primary" data-action="consent" data-member="${elder.id}">${ctx.tr("Place consent call")}</button>`;
  return html`
    <div class="row">
      <div class="main"><strong>${name}</strong><small>${ctx.tr("Last real conversation: {when}", { when: agoText(c.last_real_conversation_days) })}${c.last_with ? ` · ${ctx.tr("with {name}", { name: c.last_with })}` : ""}${starter ? ` · ${ctx.tr("Start with")}: ${starter}` : ""}</small></div>
      <div class="side">${consent}
        ${callButton(ctx, elder, elder.phone, false)}
      </div>
    </div>`;
}

function history(ctx) {
  const today = ctx.todayIst();
  const rows = ctx.data.calls;
  if (!rows.length) return html`<p class="empty">${ctx.tr("No calls yet.")}</p>`;
  return html`<ul class="rows">${join(rows.map((c) => {
    const what = (c.script?.items || []).map((i) => i.prompt || i.name).filter(Boolean).join(" · ") || c.script?.prompt || c.script?.message || "";
    return html`<li class="row"><div class="main"><strong>${dayText(istDate(c.at_ist), today)}, ${dualClock(c.at_ist)}</strong> · ${ctx.tr("{purpose} to {name}", { purpose: ctx.tr(PURPOSE[c.purpose] ?? c.purpose), name: c.member })}${c.attempt > 1 ? ` (${ctx.tr("try {n}", { n: c.attempt })})` : ""}<small>${what}</small></div><div class="side">${chip(c.status, STATUS)}</div></li>`;
  }))}</ul>`;
}

function speakPanel(ctx) {
  const elder = ctx.members("elder")[0];
  if (!elder) return "";
  const name = elder.form_of_address || elder.name;
  return html`
    <div class="card speak">
      <button class="btn primary speak-big ${voice.listening ? "busy" : ""}" data-action="speak-as" ${canHear() ? "" : "disabled"}>🎙️ ${voice.listening ? ctx.tr("Listening…") : fill(ctx.tr("Speak as {name}"), { name })}</button>
      ${voice.log.length ? html`<ul class="rows">${join(voice.log.map((r) => html`<li class="row"><div class="main"><strong>${r.who}</strong><small style="color:var(--ink)">${r.text}</small></div><div class="side">${r.badge ? chip(r.badge, TONE, VERDICT_WORDS(ctx)) : ""}</div></li>`))}</ul>` : ""}
    </div>`;
}

const VERDICT_WORDS = (ctx) => ({ saved_shared: ctx.tr("saved"), saved_private: ctx.tr("private"), escalated: ctx.tr("escalated"), dropped: ctx.tr("ignored") });

function note(ctx, rows) {
  voice.log = [...rows, ...voice.log].slice(0, KEPT);
  ctx.render();
}

async function speakAs(ctx) {
  const elder = ctx.members("elder")[0];
  if (!elder?.link_token || voice.listening) return;
  const name = elder.form_of_address || elder.name;
  setVoiceToken(elder.link_token);
  voice.listening = true;
  ctx.render();
  const text = await hear(elder.language).catch(() => null);
  voice.listening = false;
  if (!text) {
    ctx.render();
    return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
  }
  try {
    const saved = await ctx.api(`/v1/link/${elder.link_token}/intake`, { method: "POST", body: { text, language: elder.language } });
    const reply = saved.reply ?? (await ctx.api(`/v1/link/${elder.link_token}/chat`, { method: "POST", body: { text, language: elder.language } })).reply;
    const decisions = saved.decisions.filter((d) => d.kind !== "chitchat").map((d) => ({ who: "✓", text: d.summary ?? d.utterance, badge: d.verdict }));
    note(ctx, [...(reply ? [{ who: "Raag", text: reply }] : []), ...decisions, { who: name, text }]);
    ctx.refresh();
    if (reply) await speak(reply, elder.language);
  } catch (err) {
    ctx.render();
    ctx.toast(err.message);
  }
}

const simCall = (id, what) => `/v1/sim/calls/${id}/${what}`;
let playing = 0;

async function playLine(id, line) {
  const res = await fetch(simCall(id, "speak"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: line.dataset.line }) });
  if (!res.ok) throw new Error(res.status === 409 ? tr("The call has ended.") : tr("Voice is not available right now."));
  line.querySelector(".said").textContent = decodeURIComponent(res.headers.get("X-Said") ?? "");
  const audio = new Audio(URL.createObjectURL(await res.blob()));
  await new Promise((done) => {
    audio.onended = audio.onerror = done;
    audio.play().catch(done);
  });
  URL.revokeObjectURL(audio.src);
}

async function playCall(ctx, d) {
  const mine = ++playing;
  stopSpeaking();
  const root = document.querySelector(`.phone[data-call="${d.call}"]`);
  for (const line of root?.querySelectorAll("[data-line]") ?? []) {
    if (mine !== playing || !line.isConnected) return;
    line.classList.add("speaking");
    try {
      await playLine(d.call, line);
    } catch (err) {
      return ctx.toast(err.message);
    } finally {
      line.classList.remove("speaking");
    }
  }
}

async function heard(ctx, button, id) {
  if (!canHear()) return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
  playing++;
  button.classList.add("busy");
  const text = await hear("", simCall(id, "hear")).catch(() => null);
  button.classList.remove("busy");
  if (!text) ctx.toast(ctx.tr("Couldn't hear that. Try again."));
  return text;
}

function ringingCard(ctx) {
  const calls = ctx.data.app_calls ?? [];
  if (!calls.length) return "";
  const name = (id) => ctx.members("elder").find((m) => m.id === id)?.name ?? "";
  return html`<div class="card"><h2>📱 ${ctx.tr("Raag call")}</h2><div class="rows">${join(
    calls.map((c) => html`<div class="row"><div class="main"><strong>${c.answered ? ctx.tr("{name} is on the call", { name: name(c.member_id) }) : ctx.tr("Ringing on {name}'s phone", { name: name(c.member_id) })}</strong><small>${ctx.tr("She answers in Raag. Her replies are saved when she hangs up.")}</small></div></div>`),
  )}</div></div>`;
}

const callOf = (el) => el.closest(".phone")?.dataset.call;

export default {
  id: "calls",
  label: "Calls to parents",
  badge: (ctx) => (ctx.extra.calls?.length ? 1 : 0),
  load: (ctx) => ctx.api(`/v1/sim/calls?family_id=${ctx.familyId}`).catch(() => []),
  render(ctx) {
    const live = ctx.extra.calls ?? [];
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>${ctx.tr("Parents")} <small>${ctx.tr("A real family call every week matters most")}</small></h2>
            <div class="rows">${join(ctx.members("elder").map((e) => elderCard(ctx, e)))}</div>
          </div>
          <div class="card"><h2>${ctx.tr("Assistant calls")} <small>${ctx.tr("Reminders, check-ins and orders")}</small></h2>${history(ctx)}</div>
        </div>
        <div class="grid">${live.length ? renderPhone(live[0], ctx.members("child")) : ringingCard(ctx)}${speakPanel(ctx)}</div>
      </div>`;
  },
  actions: {
    "speak-as": speakAs,
    "play-call": playCall,
    async "hear-reply"(ctx, d, el) {
      const text = await heard(ctx, el, callOf(el));
      const input = document.querySelector(`[data-reply="${d.key}"]`);
      if (text && input) input.value = text;
    },
    async "hear-checkin"(ctx, d, el) {
      const id = callOf(el);
      const text = await heard(ctx, el, id);
      if (!text) return;
      const result = await ctx.api(simCall(id, "checkin"), { method: "POST", body: { text } }).catch((err) => ctx.toast(err.message));
      const list = document.querySelector(`[data-captured="${d.event}"]`);
      if (!result || !list) return;
      list.insertAdjacentHTML("afterbegin", html`<li class="row"><div class="main"><strong>${tr("She said")}</strong><small>${text}</small></div></li>${join(result.decisions.filter((x) => x.kind !== "chitchat").map((x) => html`<li class="row"><div class="main">✓ ${x.summary ?? x.kind}</div><div class="side">${chip(x.verdict, TONE, VERDICT_WORDS(ctx))}</div></li>`))}`.__html);
    },
    quick(ctx, d) {
      const input = document.querySelector(`[data-reply="${d.key}"]`);
      if (input) input.value = d.text;
    },
    answer(ctx, d) {
      const root = document.querySelector(`.phone[data-call="${d.call}"]`);
      ctx.run(() => ctx.api(`/v1/sim/calls/${d.call}/answer`, { method: "POST", body: collectAnswer(root) }), ctx.tr("Call finished. Answers saved."));
    },
    noanswer(ctx, d) {
      ctx.run(() => ctx.api(`/v1/sim/calls/${d.call}/no_answer`, { method: "POST" }), ctx.tr("No answer. Trying again in 10 minutes."));
    },
    consent(ctx, d) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}/consent_call`, { method: "POST" });
        await ctx.api("/v1/tick", { method: "POST" });
      }, ctx.tr("Consent call placed."));
    },
    ...nudgeActions,
  },
};
