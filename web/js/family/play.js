import { html, join } from "../lib.js";

const POLL_MS = 10000;
const state = { games: new Map(), kidId: null, timer: null, busy: false };

const base = (ctx, id) => `${ctx.kidBase ?? `/v1/families/${ctx.familyId}/kids/${id}`}/play`;
const sameGame = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function keep(ctx, kidId, game) {
  if (sameGame(state.games.get(kidId), game)) return;
  state.games.set(kidId, game);
  if (ctx.tab?.id === "kids") ctx.render();
}

async function poll(ctx) {
  if (document.hidden || ctx.tab?.id !== "kids" || !state.kidId || state.busy) return;
  const kidId = state.kidId;
  try {
    keep(ctx, kidId, (await ctx.api(base(ctx, kidId))).game);
  } catch {
    return;
  }
}

export function watchPlay(ctx, kid) {
  state.kidId = kid.id;
  poll(ctx);
  if (state.timer) return;
  state.timer = setInterval(() => poll(ctx), POLL_MS);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) poll(ctx);
  });
}

function status(ctx, game, name) {
  if (game.status === "won_kid") return ctx.tr("You won!");
  if (game.status === "won_elder") return ctx.tr("{name} won this time", { name });
  if (game.status === "draw") return ctx.tr("It's a draw");
  return game.your_turn ? ctx.tr("Your turn: tap a square") : ctx.tr("Waiting for {name} to play", { name });
}

function board(game) {
  const open = game.your_turn;
  return html`<div class="play-board" role="grid">${join([...game.board].map((mark, i) => html`<button class="play-cell ${mark === "X" ? "mine" : mark === "O" ? "theirs" : ""}" role="gridcell" data-action="play-cell" data-cell="${i}" aria-label="${i + 1}" ${open && mark === "." ? "" : "disabled"}>${mark === "." ? "" : mark}</button>`))}</div>`;
}

export function playCard(ctx, screen) {
  const name = screen.grandparent.word;
  const game = state.games.get(screen.child.id);
  const over = game && game.status !== "playing";
  return html`<section class="kids-sec play-card"><h3><span class="kids-sec-ico" aria-hidden="true">⭕</span> ${ctx.tr("Play tic-tac-toe with {name}", { name })}</h3>
    ${game ? html`<p class="play-status ${over ? "over" : ""}" aria-live="polite">${status(ctx, game, name)}</p>${board(game)}` : ""}
    ${!game || over ? html`<button class="btn primary play-start" data-action="play-start">${game ? ctx.tr("Play again") : ctx.tr("Start game")}</button>` : ""}
  </section>`;
}

async function send(ctx, path, body) {
  const screen = ctx.extra.kids?.screen;
  if (!screen || state.busy) return;
  state.busy = true;
  try {
    const result = await ctx.api(`${base(ctx, screen.child.id)}${path}`, { method: "POST", body });
    state.games.set(screen.child.id, result.game);
  } catch (err) {
    ctx.toast(err.message);
  } finally {
    state.busy = false;
    ctx.render();
  }
}

export const playActions = {
  "play-start": (ctx) => send(ctx, ""),
  "play-cell": (ctx, d) => send(ctx, "/move", { cell: Number(d.cell) }),
};
