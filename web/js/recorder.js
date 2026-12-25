const TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
export const MAX_SECONDS = 120;

const toDataUrl = (blob) => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(reader.result);
  reader.onerror = reject;
  reader.readAsDataURL(blob);
});

export const canRecord = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);

export async function record(onTick) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const type = TYPES.find((t) => MediaRecorder.isTypeSupported(t));
  const recorder = new MediaRecorder(stream, type ? { mimeType: type } : {});
  const chunks = [];
  const started = Date.now();
  let cancelled = false;
  recorder.ondataavailable = (ev) => ev.data.size && chunks.push(ev.data);
  const tick = setInterval(() => {
    const seconds = Math.round((Date.now() - started) / 1000);
    onTick?.(seconds);
    if (seconds >= MAX_SECONDS) recorder.stop();
  }, 250);
  const done = new Promise((resolve) => {
    recorder.onstop = async () => {
      clearInterval(tick);
      stream.getTracks().forEach((t) => t.stop());
      if (cancelled) return resolve(null);
      const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
      const seconds = Math.min(MAX_SECONDS, Math.max(1, Math.round((Date.now() - started) / 1000)));
      resolve({ blob, seconds, audio: await toDataUrl(blob) });
    };
  });
  recorder.start();
  const stop = () => {
    if (recorder.state !== "inactive") recorder.stop();
    return done;
  };
  return {
    stop,
    cancel() {
      cancelled = true;
      return stop();
    },
  };
}

export const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
