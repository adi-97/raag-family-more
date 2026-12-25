const bridge = window.RaagNative;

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

  const share = () => bridge.setLanguage(localStorage.getItem("elderLang") || "ta-IN");
  share();
  document.querySelector("#lang")?.addEventListener("change", () => setTimeout(share));

  const mic = document.querySelector("#mic");
  if (mic) {
    mic.hidden = false;
    mic.onclick = () => bridge.listen(localStorage.getItem("elderLang") || "ta-IN");
  }
}
