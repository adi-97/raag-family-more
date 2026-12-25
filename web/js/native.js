import { speak } from "./talk.js";

const bridge = window.RaagNative;
const PROMPT = { "ta-IN": "சொல்லுங்கள்", "en-IN": "Yes, tell me", "hi-IN": "जी, बोलिए", "ml-IN": "പറയൂ" };
const NOT_HEARD = { "ta-IN": "கேட்கவில்லை, மீண்டும் சொல்லுங்கள்", "en-IN": "I didn't hear that. Please say it again", "hi-IN": "सुनाई नहीं दिया, फिर से कहिए", "ml-IN": "കേട്ടില്ല, ഒന്നുകൂടി പറയൂ" };
const language = () => localStorage.getItem("elderLang") || "ta-IN";
const pick = (map) => map[language()] ?? map["en-IN"];

if (bridge) {
  document.documentElement.classList.add("in-app");

  if (!("speechSynthesis" in window)) {
    window.SpeechSynthesisUtterance = class {
      constructor(text) {
        this.text = text;
        this.lang = "ta-IN";
        this.rate = 1;
      }
    };
    window.speechSynthesis = {
      cancel: () => bridge.stopSpeaking(),
      speak: (u) => {
        bridge.speak(u.text, u.lang);
        setTimeout(() => u.onend?.(), Math.min(15000, 600 + u.text.length * 90));
      },
    };
  }

  window.raagHeard = (text) => {
    const box = document.querySelector("#say");
    const form = document.querySelector("#composer");
    if (!box || !form || !text) return;
    box.value = text;
    form.requestSubmit();
  };

  window.raagWake = async () => {
    await speak(pick(PROMPT), language());
    bridge.listen(language());
  };
  window.raagNotHeard = () => speak(pick(NOT_HEARD), language());

  const share = () => bridge.setLanguage(language());
  share();
  document.querySelector("#lang")?.addEventListener("change", () => setTimeout(share));

  const mic = document.querySelector("#mic");
  if (mic) {
    mic.hidden = false;
    mic.onclick = () => bridge.listen(language());
  }
}
