import { $ } from "../lib.js";
import { helpButton, tour } from "../tour.js";
import { FAMILY_TOUR } from "../tours.js";

const start = (force) => tour("family", FAMILY_TOUR, { lang: window.__raagCtx.lang, force, names: { elder: window.__raagCtx?.elderName() } });

$("#menu-help").append(helpButton(window.__raagCtx.lang, () => start(true)));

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
