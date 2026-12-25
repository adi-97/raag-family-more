const GREET_MS = 12000;
const FRAME_MS = 160;
const POP_MS = 600;
const WAVE = [0, 1, 2, 3, 2, 1];
const IDLE_MS = 7000;
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export const FRAMES = [1, 2, 3, 4].map((n) => `/static/img/sneham-${n}.svg`);
FRAMES.forEach((src) => { new Image().src = src; });

export const HELLO = {
  "en-IN": "Hi, I am {assistant}, your assistant",
  "ta-IN": "வணக்கம், நான் {assistant}, உங்கள் உதவியாளர்",
  "hi-IN": "नमस्ते, मैं {assistant} हूँ, आपकी सहायक",
  "ml-IN": "നമസ്കാരം, ഞാൻ {assistant}, നിങ്ങളുടെ സഹായി",
  "bn-IN": "হাই, আমি {assistant}, আপনার সহকারী",
  "gu-IN": "હાય, હું {assistant} છું, તમારી સહાયિકા",
  "kn-IN": "ನಮಸ್ಕಾರ, ನಾನು ನಿಮ್ಮ ಸಹಾಯಕ {assistant}",
  "mr-IN": "नमस्कार, मी {assistant}, तुमची सहाय्यक आहे",
  "od-IN": "ନମସ୍କାର, ମୁଁ {assistant}, ତୁମର ସହାୟିକା",
  "pa-IN": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ {assistant} ਹਾਂ, ਤੁਹਾਡੀ ਸਹਾਇਕ",
  "te-IN": "హాయ్, నేను {assistant}, మీ సహాయకురాలిని",
};

export function idleWave(img) {
  if (calm()) return;
  setInterval(() => {
    if (document.hidden || !img.isConnected || !img.getClientRects().length) return;
    WAVE.concat(0).forEach((frame, i) => setTimeout(() => { img.src = FRAMES[frame]; }, i * FRAME_MS));
  }, IDLE_MS);
}

export function snehamHello(host, onOpen) {
  const el = document.createElement("div");
  el.className = "assist-hello";
  el.hidden = true;
  el.innerHTML = `
    <button type="button" class="assist-hello-close" aria-label="close">×</button>
    <button type="button" class="assist-hello-body">
      <span class="assist-hello-text"></span>
      <img class="assist-doodle" src="${FRAMES[0]}" alt="" width="150" height="150">
    </button>`;
  host.prepend(el);
  const doodle = el.querySelector(".assist-doodle");
  const text = el.querySelector(".assist-hello-text");
  const timers = [];
  let greeted = false;

  const dismiss = () => {
    timers.splice(0).forEach((t) => { clearTimeout(t); clearInterval(t); });
    el.hidden = true;
  };
  const wave = () => {
    let step = 0;
    timers.push(setInterval(() => { doodle.src = FRAMES[WAVE[step++ % WAVE.length]]; }, FRAME_MS));
  };
  el.querySelector(".assist-hello-close").addEventListener("click", dismiss);
  el.querySelector(".assist-hello-body").addEventListener("click", () => {
    dismiss();
    onOpen();
  });

  return {
    dismiss,
    close(label) {
      el.querySelector(".assist-hello-close").setAttribute("aria-label", label);
    },
    say(message) {
      text.textContent = message;
    },
    greet() {
      if (greeted) return;
      greeted = true;
      dismiss();
      el.hidden = false;
      if (!calm()) timers.push(setTimeout(wave, POP_MS));
      timers.push(setTimeout(dismiss, GREET_MS));
    },
  };
}

export function floatingSneham(onTap) {
  const root = document.createElement("aside");
  root.className = "assist sneham-float";
  root.innerHTML = `<button type="button" class="sneham-face" aria-label="Sneham"><img src="${FRAMES[0]}" alt="" width="72" height="72"></button>`;
  document.body.append(root);
  root.querySelector(".sneham-face").addEventListener("click", onTap);
  idleWave(root.querySelector(".sneham-face img"));
  return snehamHello(root, onTap);
}
