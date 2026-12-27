import { html, join } from "../lib.js";
import { checkTttWinner, chooseFriendlyAiMove } from "../tictactoe.js";
import { burst } from "./kids-look.js";

const THINK_MS = 450;
const TILES = [
  { game: "sudoku", icon: "🔢", label: "Sudoku" },
  { game: "crossword", icon: "📰", label: "Crossword" },
  { game: "garden", icon: "🌼", label: "Jasmine Garden", little: true },
];
const boards = new Map();
const fresh = () => ({ cells: Array(9).fill(""), result: null, thinking: false });

function boardOf(kidId) {
  if (!boards.has(kidId)) boards.set(kidId, fresh());
  return boards.get(kidId);
}

function status(ctx, board) {
  if (board.result?.who === "X") return `🎉 ${ctx.tr("You won!")}`;
  if (board.result?.who === "O") return ctx.tr("The computer won this time");
  if (board.result) return ctx.tr("It's a draw");
  return board.thinking ? ctx.tr("The computer is thinking…") : ctx.tr("Your turn: tap a square");
}

export function soloCard(ctx, screen) {
  const board = boardOf(screen.child.id);
  const cell = (mark, i) => html`<button type="button" class="play-cell ${mark === "X" ? "mine" : mark === "O" ? "theirs" : ""} ${board.result?.line.includes(i) ? "line" : ""}" data-action="solo-cell" data-cell="${i}" aria-label="${i + 1}${mark ? ` ${mark}` : ""}" ${mark || board.result || board.thinking ? "disabled" : ""}>${mark}</button>`;
  return html`<section class="kids-sec play-card solo-card"><h3><span class="kids-sec-ico" aria-hidden="true">🤖</span> ${ctx.tr("Play tic-tac-toe with the computer")}</h3>
    <p class="play-status ${board.result ? "over" : ""}" aria-live="polite">${status(ctx, board)}</p>
    <div class="play-board">${join(board.cells.map(cell))}</div>
    ${board.result ? html`<button type="button" class="btn primary play-start" data-action="solo-again">${ctx.tr("Play again")}</button>` : ""}
  </section>`;
}

export function gameTiles(ctx, screen) {
  const tiles = TILES.filter((t) => t.little || screen.mode !== "little");
  return html`<section class="kids-sec"><h3><span class="kids-sec-ico" aria-hidden="true">🎯</span> ${ctx.tr("More games")}</h3>
    <div class="kids-tiles">${join(tiles.map((t) => html`<a class="kids-tile" href="/games?g=${t.game}&from=kids"><span aria-hidden="true">${t.icon}</span> <strong>${ctx.tr(t.label)}</strong></a>`))}</div>
  </section>`;
}

function show(ctx) {
  if (ctx.tab?.id === "kids") ctx.render();
}

function settle(ctx, board) {
  board.result = checkTttWinner(board.cells);
  show(ctx);
  if (board.result?.who === "X") burst(document.querySelector(".solo-card .play-status"));
}

export const soloActions = {
  "solo-cell"(ctx, d) {
    const board = boardOf(ctx.extra.kids?.screen?.child.id);
    const at = Number(d.cell);
    if (board.thinking || board.result || board.cells[at]) return;
    board.cells[at] = "X";
    board.thinking = !checkTttWinner(board.cells);
    settle(ctx, board);
    if (!board.thinking) return;
    setTimeout(() => {
      board.cells[chooseFriendlyAiMove(board.cells)] = "O";
      board.thinking = false;
      settle(ctx, board);
    }, THINK_MS);
  },
  "solo-again"(ctx) {
    boards.set(ctx.extra.kids?.screen?.child.id, fresh());
    ctx.render();
  },
};
