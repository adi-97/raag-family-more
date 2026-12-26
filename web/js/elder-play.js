import { api, esc } from "./lib.js";
import { pick } from "./languages.js";

const POLL_MS = 10000;
const WORDS = {
  title: ["Tic-tac-toe with {name}", "{name}-உடன் டிக்-டாக்-டோ", "{name} के साथ टिक-टैक-टो", "{name}-നോടൊപ്പം ടിക്-ടാക്-ടോ", "{name}-এর সাথে টিক-ট্যাক-টো", "{name} સાથે ટિક-ટેક-ટો", "{name} ಜೊತೆ ಟಿಕ್-ಟ್ಯಾಕ್-ಟೋ", "{name} सोबत टिक-टॅक-टो", "{name} ସହିତ ଟିକ୍-ଟ୍ୟାକ୍-ଟୋ", "{name} ਨਾਲ ਟਿਕ-ਟੈਕ-ਟੋ", "{name} తో టిక్-టాక్-టో"],
  yourTurn: ["{name} played! Your turn", "{name} விளையாடிவிட்டார்! உங்கள் முறை", "{name} ने खेल लिया! आपकी बारी", "{name} കളിച്ചു! നിങ്ങളുടെ ഊഴം", "{name} খেলেছে! এবার আপনার পালা", "{name} રમી ગયા! હવે તમારો વારો", "{name} ಆಡಿದರು! ಈಗ ನಿಮ್ಮ ಸರದಿ", "{name} खेळले! आता तुमची पाळी", "{name} ଖେଳିଲେ! ଏବେ ଆପଣଙ୍କ ପାଳି", "{name} ਨੇ ਖੇਡ ਲਿਆ! ਹੁਣ ਤੁਹਾਡੀ ਵਾਰੀ", "{name} ఆడారు! ఇప్పుడు మీ వంతు"],
  waiting: ["Waiting for {name} to play", "{name} விளையாடக் காத்திருக்கிறோம்", "{name} के खेलने का इंतज़ार है", "{name} കളിക്കാൻ കാത്തിരിക്കുന്നു", "{name}-এর খেলার অপেক্ষায়", "{name}ના રમવાની રાહ જોઈએ છીએ", "{name} ಆಡುವುದನ್ನು ಕಾಯುತ್ತಿದ್ದೇವೆ", "{name} यांच्या खेळण्याची वाट पाहत आहोत", "{name} ଖେଳିବାକୁ ଅପେକ୍ଷା କରୁଛୁ", "{name} ਦੇ ਖੇਡਣ ਦੀ ਉਡੀਕ ਹੈ", "{name} ఆడడం కోసం ఎదురుచూస్తున్నాం"],
  won: ["You won! Well done!", "நீங்கள் ஜெயித்துவிட்டீர்கள்! அருமை!", "आपकी जीत हुई! बहुत बढ़िया!", "നിങ്ങൾ ജയിച്ചു! വളരെ നന്നായി!", "আপনি জিতেছেন! চমৎকার!", "તમે જીતી ગયા! બહુ સરસ!", "ನೀವು ಗೆದ್ದಿರಿ! ಬಹಳ ಚೆನ್ನಾಗಿದೆ!", "तुम्ही जिंकलात! खूप छान!", "ଆପଣ ଜିତିଲେ! ବହୁତ ଭଲ!", "ਤੁਸੀਂ ਜਿੱਤ ਗਏ! ਬਹੁਤ ਵਧੀਆ!", "మీరు గెలిచారు! చాలా బాగుంది!"],
  lost: ["{name} won this time", "இந்த முறை {name} ஜெயித்தார்", "इस बार {name} की जीत हुई", "ഇത്തവണ {name} ജയിച്ചു", "এবার {name} জিতেছে", "આ વખતે {name} જીત્યાં", "ಈ ಬಾರಿ {name} ಗೆದ್ದರು", "या वेळी {name} यांचा विजय झाला", "ଏଥର {name} ଜିତିଲେ", "ਇਸ ਵਾਰ {name} ਜਿੱਤੇ", "ఈసారి {name} గెలిచారు"],
  draw: ["It's a draw", "ஆட்டம் சமம்", "बराबरी रही", "കളി സമനിലയിൽ", "খেলা ড্র হলো", "રમત ડ્રો થઈ", "ಆಟ ಡ್ರಾ ಆಯಿತು", "खेळ बरोबरीत सुटला", "ଖେଳ ଡ୍ର ହେଲା", "ਖੇਡ ਬਰਾਬਰ ਰਹੀ", "ఆట డ్రా అయింది"],
};

const state = { token: null, lang: () => "ta-IN", games: [], shown: "", box: null, timer: null, busy: false };
const say = (key, name = "") => pick(WORDS[key], state.lang()).replaceAll("{name}", name);

function line(game) {
  if (game.status === "won_elder") return say("won");
  if (game.status === "won_kid") return say("lost", game.opponent);
  if (game.status === "draw") return say("draw");
  return game.your_turn ? say("yourTurn", game.opponent) : say("waiting", game.opponent);
}

function cells(game) {
  return [...game.board]
    .map((mark, i) => `<button type="button" class="play-cell ${mark === "X" ? "theirs" : mark === "O" ? "mine" : ""}" data-game="${game.id}" data-cell="${i}" aria-label="${i + 1}" ${game.your_turn && mark === "." ? "" : "disabled"}>${mark === "." ? "" : mark}</button>`)
    .join("");
}

function paint() {
  const key = JSON.stringify([state.games, state.lang()]);
  if (key === state.shown) return;
  state.shown = key;
  if (!state.box) return;
  state.box.hidden = !state.games.length;
  state.box.innerHTML = state.games
    .map(
      (g) => `<article class="play-game ${g.your_turn ? "your-turn" : ""}">
        <h3 class="play-title">🎲 ${esc(say("title", g.opponent))}</h3>
        <p class="play-line" aria-live="polite">${esc(line(g))}</p>
        <div class="play-board" role="grid">${cells(g)}</div>
      </article>`,
    )
    .join("");
}

async function load() {
  if (document.hidden || state.busy || !state.token) return;
  try {
    state.games = (await api(`/v1/link/${state.token}/play`)).games;
  } catch {
    return;
  }
  paint();
}

async function tap(event) {
  const cell = event.target.closest(".play-cell");
  if (!cell || cell.disabled || state.busy) return;
  state.busy = true;
  try {
    const { game } = await api(`/v1/link/${state.token}/play/${cell.dataset.game}/move`, { method: "POST", body: { cell: Number(cell.dataset.cell) } });
    state.games = state.games.map((g) => (g.id === game.id ? game : g));
  } catch {
    state.busy = false;
    return load();
  }
  state.busy = false;
  paint();
}

export function watchPlay(token, lang) {
  state.token = token;
  state.lang = lang;
  if (state.timer) return;
  const host = document.getElementById("contacts-card");
  if (!host) return;
  state.box = document.createElement("div");
  state.box.className = "play-box";
  state.box.hidden = true;
  state.box.addEventListener("click", tap);
  host.append(state.box);
  state.timer = setInterval(load, POLL_MS);
  document.addEventListener("visibilitychange", load);
  document.getElementById("lang")?.addEventListener("change", () => setTimeout(paint));
  load();
}
