import { speechCode } from "./languages.js";
import { authHeaders } from "./lib.js";

const RATE = 16000;
const LOUD = 0.02;
const WAIT_MS = 5000;
const QUIET_MS = 2000;
const MAX_MS = 20000;
const KEEP = 30;

const clips = new Map();
let token = null;
let current = null;
let finish = null;
let turn = 0;
let state = "quiet";
let saying = "";

export const setVoiceToken = (value) => {
  token = value;
};

const OPEN_MS = 8000;

export function openMic(constraints) {
  const asked = navigator.mediaDevices.getUserMedia({ audio: constraints });
  let late = false;
  const timeout = new Promise((_, reject) => setTimeout(() => {
    late = true;
    reject(new Error("mic_timeout"));
  }, OPEN_MS));
  asked.then((s) => late && s.getTracks().forEach((t) => t.stop()), () => {});
  return Promise.race([asked, timeout]);
}

export const canHear = () => Boolean(navigator.mediaDevices?.getUserMedia && (window.AudioContext || window.webkitAudioContext));

function announce(next) {
  if (state === next) return;
  state = next;
  document.dispatchEvent(new CustomEvent("raag:voice", { detail: { state, text: saying } }));
}

export const voiceState = () => state;
export const spokenText = () => saying;

export function stopSpeaking() {
  turn += 1;
  current?.pause();
  current = null;
  window.speechSynthesis?.cancel();
  const done = finish;
  finish = null;
  done?.();
  announce("quiet");
}

export function pauseSpeaking() {
  if (state !== "speaking") return false;
  if (current) current.pause();
  else window.speechSynthesis?.pause();
  announce("paused");
  return true;
}

export function resumeSpeaking() {
  if (state !== "paused") return false;
  if (current) current.play().catch(() => stopSpeaking());
  else window.speechSynthesis?.resume();
  announce("speaking");
  return true;
}

function deviceSpeak(text, lang) {
  if (!("speechSynthesis" in window)) return Promise.resolve();
  return new Promise((resolve) => {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = speechCode(lang);
    u.rate = 0.85;
    u.onend = u.onerror = resolve;
    finish = resolve;
    speechSynthesis.speak(u);
  });
}

async function clip(text, lang, endpoint) {
  const target = endpoint ?? `/v1/link/${token}/speak`;
  const key = `${target}|${lang}|${text}`;
  if (clips.has(key)) return clips.get(key);
  const res = await fetch(target, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ text, language: lang }),
  });
  if (!res.ok) return null;
  const url = URL.createObjectURL(await res.blob());
  clips.set(key, url);
  if (clips.size > KEEP) {
    const [oldest, old] = clips.entries().next().value;
    clips.delete(oldest);
    URL.revokeObjectURL(old);
  }
  return url;
}

export async function speak(text, lang, endpoint) {
  stopSpeaking();
  const mine = turn;
  if (!text) return;
  saying = text;
  announce("thinking");
  const url = token || endpoint ? await clip(text, lang, endpoint).catch(() => null) : null;
  if (mine !== turn) return;
  announce("speaking");
  if (!url) {
    await deviceSpeak(text, lang);
  } else {
    const audio = new Audio(url);
    current = audio;
    await new Promise((resolve) => {
      finish = resolve;
      audio.onended = audio.onerror = resolve;
      audio.play().catch(() => {
        current = null;
        deviceSpeak(text, lang).then(resolve);
      });
    });
    if (current === audio) current = null;
  }
  if (mine === turn) {
    finish = null;
    announce("quiet");
  }
}

export function wav(chunks, from) {
  const total = chunks.reduce((n, c) => n + c.length, 0);
  const step = from / RATE;
  const count = Math.floor(total / step);
  const out = new DataView(new ArrayBuffer(44 + count * 2));
  const text = (at, s) => [...s].forEach((ch, i) => out.setUint8(at + i, ch.charCodeAt(0)));
  text(0, "RIFF");
  out.setUint32(4, 36 + count * 2, true);
  text(8, "WAVEfmt ");
  out.setUint32(16, 16, true);
  out.setUint16(20, 1, true);
  out.setUint16(22, 1, true);
  out.setUint32(24, RATE, true);
  out.setUint32(28, RATE * 2, true);
  out.setUint16(32, 2, true);
  out.setUint16(34, 16, true);
  text(36, "data");
  out.setUint32(40, count * 2, true);
  const all = new Float32Array(total);
  let at = 0;
  for (const c of chunks) {
    all.set(c, at);
    at += c.length;
  }
  for (let i = 0; i < count; i++) {
    const start = Math.floor(i * step);
    const end = Math.max(start + 1, Math.floor((i + 1) * step));
    let sum = 0;
    for (let j = start; j < end && j < total; j++) sum += all[j];
    const v = Math.max(-1, Math.min(1, sum / (end - start)));
    out.setInt16(44 + i * 2, v < 0 ? v * 0x8000 : v * 0x7fff, true);
  }
  return new Blob([out.buffer], { type: "audio/wav" });
}

function record() {
  return openMic({ channelCount: 1, echoCancellation: true, noiseSuppression: true }).then((stream) => new Promise((resolve) => {
    const Context = window.AudioContext || window.webkitAudioContext;
    const ctx = new Context();
    const source = ctx.createMediaStreamSource(stream);
    const node = ctx.createScriptProcessor(4096, 1, 1);
    const chunks = [];
    const began = performance.now();
    let heard = 0;
    let lastLoud = 0;
    let ended = false;
    const finish = () => {
      if (ended) return;
      ended = true;
      clearTimeout(cap);
      node.onaudioprocess = null;
      node.disconnect();
      source.disconnect();
      stream.getTracks().forEach((t) => t.stop());
      ctx.close();
      resolve(heard ? wav(chunks, ctx.sampleRate) : null);
    };
    node.onaudioprocess = (ev) => {
      const data = ev.inputBuffer.getChannelData(0);
      chunks.push(new Float32Array(data));
      let sum = 0;
      for (let i = 0; i < data.length; i++) sum += data[i] * data[i];
      const now = performance.now();
      if (Math.sqrt(sum / data.length) > LOUD) {
        heard = heard || now;
        lastLoud = now;
      }
      const done = now - began > MAX_MS || (!heard && now - began > WAIT_MS) || (heard && now - lastLoud > QUIET_MS);
      if (done) finish();
    };
    const cap = setTimeout(finish, MAX_MS + 1000);
    source.connect(node);
    node.connect(ctx.destination);
    ctx.resume?.().catch(finish);
  }));
}

export async function hear(lang, endpoint) {
  if (!endpoint && !token) return null;
  stopSpeaking();
  const busy = (on) => document.dispatchEvent(new CustomEvent("raag:mic-busy", { detail: { on } }));
  busy(true);
  const audio = await record().finally(() => busy(false));
  return audio ? transcribe(audio, lang, endpoint) : null;
}

export async function transcribe(audio, lang, endpoint) {
  const url = endpoint ?? (token && `/v1/link/${token}/hear`);
  if (!url) return null;
  const res = await fetch(`${url}?language=${encodeURIComponent(lang)}`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "audio/wav" }),
    body: audio,
  });
  if (!res.ok) return null;
  return (await res.json()).text || null;
}
