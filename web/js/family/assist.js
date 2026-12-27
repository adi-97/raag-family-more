import { FRAMES, HELLO, draggable, idleWave, snehamHello } from "../sneham.js";
import { canHear, hear } from "../talk.js";

const HIDDEN_ON = new Set(["kids"]);

export function mountAssist(ctx, open) {
  const root = document.createElement("aside");
  root.className = "assist";
  root.innerHTML = `
    <div class="assist-panel" hidden>
      <p class="assist-reply" aria-live="polite"></p>
      <form class="assist-form">
        <input name="q" autocomplete="off" maxlength="1000">
        <button type="button" class="assist-mic" data-assist="mic" >🎙️</button>
        <button type="submit" class="assist-send"></button>
      </form>
    </div>
    <button type="button" class="assist-pill" data-assist="toggle"><img class="assist-face" src="${FRAMES[0]}" alt="" width="34" height="34"> <b></b></button>`;
  document.body.append(root);
  const panel = root.querySelector(".assist-panel");
  const form = root.querySelector("form");
  const input = form.elements.q;
  const reply = root.querySelector(".assist-reply");
  const mic = root.querySelector(".assist-mic");
  const member = () => ctx.owner() ?? ctx.members("adult")[0];
  const hello = snehamHello(root, () => setOpen(true));
  idleWave(root.querySelector(".assist-face"));
  draggable(root, root.querySelector(".assist-pill"), "family");
  const setOpen = (on) => {
    hello.dismiss();
    panel.hidden = !on;
    root.classList.toggle("open", on);
    if (on) input.focus();
  };

  async function ask(text) {
    const me = member();
    if (!me || !text.trim()) return;
    root.classList.add("busy");
    reply.textContent = "…";
    try {
      const body = await ctx.api(`/v1/families/${ctx.familyId}/members/${me.id}/assist`, {
        method: "POST",
        body: { text: text.trim(), screen: ctx.tab.id, language: ctx.lang },
      });
      reply.textContent = body.reply;
      input.value = "";
      if (body.open) open(body.open);
      if (body.decisions?.length) ctx.refresh();
    } catch (err) {
      reply.textContent = err.message;
    } finally {
      root.classList.remove("busy");
    }
  }

  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    ev.stopPropagation();
    ask(input.value);
  });
  root.addEventListener("click", async (ev) => {
    const what = ev.target.closest("[data-assist]")?.dataset.assist;
    if (what === "toggle") setOpen(panel.hidden);
    if (what !== "mic") return;
    const me = member();
    if (!me) return;
    mic.classList.add("live");
    reply.textContent = ctx.tr("Listening…");
    const text = await hear(ctx.lang, `/v1/families/${ctx.familyId}/members/${me.id}/hear`).catch(() => null);
    mic.classList.remove("live");
    if (text) {
      input.value = text;
      ask(text);
    } else reply.textContent = ctx.tr("Couldn't hear that. Try again.");
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !panel.hidden) setOpen(false);
  });

  return function sync() {
    root.hidden = !ctx.familyId || !ctx.data || HIDDEN_ON.has(ctx.tab.id) || !member();
    root.querySelector(".assist-pill b").textContent = ctx.say(ctx.tr("Ask {assistant}"));
    form.querySelector(".assist-send").textContent = ctx.tr("Send");
    input.placeholder = ctx.tr("Tell an update, ask how, or say where to go");
    mic.hidden = !canHear();
    mic.setAttribute("aria-label", ctx.tr("Speak"));
    hello.say(ctx.say(HELLO[ctx.lang] ?? ctx.tr(HELLO["en-IN"])));
    if (!root.hidden) hello.greet();
  };
}
