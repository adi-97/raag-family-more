const SEEN_KEY = "raag.urgentSeen";
const TONES = [880, 660, 880];
const TONE_MS = 180;

const seen = new Set(JSON.parse(sessionStorage.getItem(SEEN_KEY) ?? "[]"));
let primed = false;

function chime() {
  const Audio = window.AudioContext ?? window.webkitAudioContext;
  if (!Audio) return;
  const audio = new Audio();
  TONES.forEach((freq, i) => {
    const osc = audio.createOscillator();
    const gain = audio.createGain();
    const start = audio.currentTime + (i * TONE_MS) / 1000;
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0.25, start);
    gain.gain.exponentialRampToValueAtTime(0.001, start + TONE_MS / 1000);
    osc.connect(gain).connect(audio.destination);
    osc.start(start);
    osc.stop(start + TONE_MS / 1000);
  });
  setTimeout(() => audio.close(), TONES.length * TONE_MS + 300);
}

function show(ctx, alert) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  const note = new Notification(`🚨 ${ctx.tr("Urgent")}`, { body: ctx.local(alert.text), tag: `raag-alert-${alert.id}`, icon: "/static/img/favicon.png" });
  note.onclick = () => {
    window.focus();
    note.close();
  };
}

export function askOnce() {
  if ("Notification" in window && Notification.permission === "default") Notification.requestPermission().catch(() => {});
}

export function checkUrgent(ctx) {
  const urgent = (ctx.data?.alerts ?? []).filter((a) => a.level === "urgent" && !a.handled_by);
  const fresh = urgent.filter((a) => !seen.has(a.id));
  fresh.forEach((a) => seen.add(a.id));
  sessionStorage.setItem(SEEN_KEY, JSON.stringify([...seen]));
  if (!primed) {
    primed = true;
    return;
  }
  if (!fresh.length) return;
  chime();
  fresh.forEach((a) => show(ctx, a));
}

const urlKey = (text) => {
  const b = atob((text + "=".repeat((4 - (text.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(b, (c) => c.charCodeAt(0));
};

export const pushSupported = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window && window.isSecureContext;

export async function pushState() {
  if (!pushSupported()) return "unsupported";
  const reg = await navigator.serviceWorker.getRegistration("/");
  const sub = await reg?.pushManager.getSubscription();
  return sub ? "on" : Notification.permission === "denied" ? "blocked" : "off";
}

export async function enablePush(ctx) {
  const { key } = await ctx.api("/v1/push/key");
  if (!key) throw new Error(ctx.tr("Phone alerts are not set up on this server."));
  if ((await Notification.requestPermission()) !== "granted") throw new Error(ctx.tr("Allow notifications for Raag in your browser settings first."));
  const reg = await navigator.serviceWorker.register("/sw.js", { scope: "/" });
  await navigator.serviceWorker.ready;
  const sub = (await reg.pushManager.getSubscription()) ?? (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlKey(key) }));
  const json = sub.toJSON();
  await ctx.api("/v1/push/subscribe", { method: "POST", body: { endpoint: json.endpoint, keys: json.keys } });
}

export async function disablePush(ctx) {
  const reg = await navigator.serviceWorker.getRegistration("/");
  const sub = await reg?.pushManager.getSubscription();
  if (!sub) return;
  await ctx.api("/v1/push/unsubscribe", { method: "POST", body: { endpoint: sub.endpoint } }).catch(() => {});
  await sub.unsubscribe();
}
