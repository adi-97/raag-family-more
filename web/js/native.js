import { speak } from "./talk.js";
import { pick } from "./languages.js";

const bridge = window.RaagNative;
const PROMPT = ["Yes, tell me", "சொல்லுங்கள்", "जी, बोलिए", "പറയൂ", "হ্যাঁ, বলো", "હા, મને કહો", "ಹೌದು, ಹೇಳಿ", "हो, मला सांगा", "ହଁ, ମୋତେ କୁହ", "ਹਾਂ, ਮੈਨੂੰ ਦੱਸੋ", "సరే, చెప్పు"];
const NOT_HEARD = ["I didn't hear that. Please say it again", "கேட்கவில்லை, மீண்டும் சொல்லுங்கள்", "सुनाई नहीं दिया, फिर से कहिए", "കേട്ടില്ല, ഒന്നുകൂടി പറയൂ", "আমি সেটা শুনতে পাইনি। অনুগ্রহ করে আবার বলুন", "મેં તે સાંભળ્યું નહીં. મહેરબાની કરીને ફરીથી કહો", "ನನಗೆ ಅದು ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಅದನ್ನು ಮತ್ತೊಮ್ಮೆ ಹೇಳಿ", "मला ते ऐकू आले नाही. कृपया ते पुन्हा सांगा", "ମୁଁ ତାହା ଶୁଣିଲି ନାହିଁ। ଦୟାକରି ପୁଣି ଥରେ କୁହନ୍ତୁ", "ਮੈਨੂੰ ਉਹ ਨਹੀਂ ਸੁਣਾਈ ਦਿੱਤਾ। ਕਿਰਪਾ ਕਰਕੇ ਇਸਨੂੰ ਦੁਬਾਰਾ ਕਹੋ", "నాకు అది వినబడలేదు. దయచేసి మళ్ళీ చెప్పండి"];
const language = () => localStorage.getItem("elderLang") || "ta-IN";
const say = (row) => pick(row, language());

if (bridge) {
  document.documentElement.classList.add("in-app");

  if (bridge.speak) {
    window.SpeechSynthesisUtterance = class {
      constructor(text) {
        this.text = text;
        this.lang = "ta-IN";
        this.rate = 1;
      }
    };
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: {
        cancel: () => bridge.stopSpeaking(),
        speak: (u) => {
          bridge.speak(u.text, u.lang);
          setTimeout(() => u.onend?.(), Math.min(15000, 600 + u.text.length * 90));
        },
      },
    });
  }

  window.raagHeard = (text) => {
    const box = document.querySelector("#say");
    const form = document.querySelector("#composer");
    if (!box || !form || !text) return;
    box.value = text;
    form.requestSubmit();
  };

  window.raagWake = async () => {
    await speak(say(PROMPT), language());
    bridge.listen(language());
  };
  window.raagNotHeard = () => speak(say(NOT_HEARD), language());

  const share = () => bridge.setLanguage(language());
  share();
  document.querySelector("#lang")?.addEventListener("change", () => setTimeout(share));

  const mic = document.querySelector("#mic");
  if (mic) {
    mic.hidden = false;
    mic.onclick = () => bridge.listen(language());
  }
}
