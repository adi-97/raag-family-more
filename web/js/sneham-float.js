import { storedLanguage } from "./languages.js";
import { FROM_KIDS } from "./games-place.js";
import { HELLO, floatingSneham } from "./sneham.js";

if (!FROM_KIDS) showSneham();

function showSneham() {
  const page = document.body.dataset.sneham ?? "page";
  const lang = storedLanguage(page === "start" ? "familyLang" : "elderLang");
  const sneham = floatingSneham(() => (page === "start" ? location.assign("/family") : history.length > 1 ? history.back() : location.assign("/elder")));
  sneham.say((HELLO[lang] ?? HELLO["en-IN"]).replace("{assistant}", "Sneham"));
  sneham.greet();
}
