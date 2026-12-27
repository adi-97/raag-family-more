const WINS_TTT = [
  [0, 1, 2], [3, 4, 5], [6, 7, 8],
  [0, 3, 6], [1, 4, 7], [2, 5, 8],
  [0, 4, 8], [2, 4, 6],
];

export function checkTttWinner(b) {
  for (const line of WINS_TTT) {
    const [a, c, d] = line;
    if (b[a] && b[a] === b[c] && b[a] === b[d]) return { who: b[a], line };
  }
  if (b.every(Boolean)) return { who: "D", line: [] };
  return null;
}

export function chooseFriendlyAiMove(b) {
  const open = b.map((v, i) => (v ? -1 : i)).filter((i) => i >= 0);
  if (!open.length) return -1;
  for (const [a, c, d] of WINS_TTT) {
    const line = [a, c, d];
    const os = line.filter((i) => b[i] === "O");
    const empty = line.filter((i) => !b[i]);
    if (os.length === 2 && empty.length === 1) return empty[0];
  }
  if (Math.random() < 0.78) {
    for (const [a, c, d] of WINS_TTT) {
      const line = [a, c, d];
      const xs = line.filter((i) => b[i] === "X");
      const empty = line.filter((i) => !b[i]);
      if (xs.length === 2 && empty.length === 1) return empty[0];
    }
  }
  if (!b[4] && Math.random() < 0.65) return 4;
  const corners = [0, 2, 6, 8].filter((i) => !b[i]);
  if (corners.length && Math.random() < 0.65) return corners[Math.floor(Math.random() * corners.length)];
  return open[Math.floor(Math.random() * open.length)];
}
