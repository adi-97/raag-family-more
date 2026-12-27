import { openMic, wav } from "./talk.js";

const FRAME = 2048;
const MIN_LOUD = 0.018;
const RATIO = { idle: 2.6, barge: 4.2 };
const START_MS = 220;
const MIN_MS = 450;
const QUIET_MS = 1800;
const MAX_MS = 20000;
const PRE_MS = 350;
const SETTLE_MS = 600;
const CALM = 0.96;
const FAST = 0.8;
export function createListener({ onStart, onUtterance, onLevel, onCancel } = {}) {
  let stream = null;
  let ctx = null;
  let source = null;
  let node = null;
  let mode = "idle";
  let changedAt = 0;
  let floor = MIN_LOUD / 2;
  let boost = 1;
  let pre = [];
  let chunks = [];
  let loudSince = 0;
  let speechAt = 0;
  let lastLoud = 0;
  let speaking = false;

  const frameMs = () => (FRAME / (ctx?.sampleRate ?? 48000)) * 1000;

  function reset() {
    chunks = [];
    loudSince = 0;
    speechAt = 0;
    lastLoud = 0;
    speaking = false;
  }

  function end(now) {
    const long = lastLoud - speechAt;
    const audio = long >= MIN_MS ? wav(chunks, ctx.sampleRate) : null;
    reset();
    if (audio) onUtterance?.(audio);
    else onLevel?.(0, now);
  }

  function frame(data) {
    const now = performance.now();
    let sum = 0;
    for (let i = 0; i < data.length; i++) sum += data[i] * data[i];
    const level = Math.sqrt(sum / data.length);
    onLevel?.(level, now);
    if (mode === "off") return;
    const settling = now - changedAt < SETTLE_MS;
    const gate = Math.max(MIN_LOUD, floor * RATIO[mode === "barge" ? "barge" : "idle"]) * boost;
    const loud = level > gate && !settling;
    const copy = new Float32Array(data);
    if (!speaking) {
      floor = floor * (mode === "barge" || settling ? FAST : CALM) + level * (1 - (mode === "barge" || settling ? FAST : CALM));
      pre.push(copy);
      while (pre.length * frameMs() > PRE_MS) pre.shift();
      if (!loud) {
        loudSince = 0;
        return;
      }
      loudSince ||= now;
      if (now - loudSince < START_MS) return;
      speaking = true;
      speechAt = loudSince;
      lastLoud = now;
      chunks = [...pre];
      pre = [];
      onStart?.();
      return;
    }
    chunks.push(copy);
    if (loud) lastLoud = now;
    if (now - lastLoud > QUIET_MS || now - speechAt > MAX_MS) end(now);
  }

  return {
    async start() {
      if (stream) return true;
      try {
        stream = await openMic({ channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true });
      } catch (err) {
        stream = null;
        return err?.message === "mic_timeout" ? "busy" : false;
      }
      const Context = window.AudioContext || window.webkitAudioContext;
      ctx = new Context();
      source = ctx.createMediaStreamSource(stream);
      node = ctx.createScriptProcessor(FRAME, 1, 1);
      node.onaudioprocess = (ev) => frame(ev.inputBuffer.getChannelData(0));
      source.connect(node);
      node.connect(ctx.destination);
      await ctx.resume?.().catch(() => {});
      changedAt = performance.now();
      return true;
    },
    stop() {
      const cut = speaking;
      node?.disconnect();
      source?.disconnect();
      stream?.getTracks().forEach((t) => t.stop());
      ctx?.close().catch(() => {});
      stream = ctx = source = node = null;
      reset();
      pre = [];
      if (cut) onCancel?.();
    },
    resume() {
      return ctx?.resume?.().catch(() => {});
    },
    setMode(next) {
      if (next === mode) return;
      const cut = next === "off" && speaking;
      if (cut) reset();
      mode = next;
      changedAt = performance.now();
      if (cut) onCancel?.();
    },
    harder() {
      boost = Math.min(boost * 1.25, 2.5);
    },
    easier() {
      boost = 1;
    },
    get on() {
      return Boolean(stream);
    },
    get busy() {
      return speaking;
    },
  };
}
