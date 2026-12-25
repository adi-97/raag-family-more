import { $ } from "../lib.js";
import { helpButton, tour } from "../tour.js";
import { FAMILY_TOUR } from "../tours.js";

const start = (force) => tour("family", FAMILY_TOUR, { lang: "en-IN", force });

$("#seed").before(helpButton("en-IN", () => start(true)));

const ready = () => !$("#page .skeleton");
if (ready()) setTimeout(() => start(false), 300);
else {
  const watch = new MutationObserver(() => {
    if (!ready()) return;
    watch.disconnect();
    setTimeout(() => start(false), 300);
  });
  watch.observe($("#page"), { childList: true, subtree: true });
}
