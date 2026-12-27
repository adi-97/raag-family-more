import { html, join } from "../lib.js";
import { ELDER_THEMES, FAMILY_THEMES, themeName } from "../themes.js";

const kidThemeName = (ctx, id) => ctx.t[`kid${id[0].toUpperCase()}${id.slice(1)}`] ?? id;
const NAMERS = {
  family: (ctx, id) => themeName(FAMILY_THEMES, id, ctx.lang),
  elder: (ctx, id) => themeName(ELDER_THEMES, id, ctx.lang),
  kids: kidThemeName,
};
const SCREEN_LABEL = { family: "Family app", elder: "Her screen", kids: "Kids corner" };

function themePicker(ctx, screen, prefs) {
  const options = prefs.theme_choices[screen].map((id) => html`<option value="${id}" ${id === prefs.themes[screen] ? "selected" : ""}>${NAMERS[screen](ctx, id)}</option>`);
  return html`<label class="field">${ctx.tr(SCREEN_LABEL[screen])}<select name="theme-${screen}">${join(options)}</select></label>`;
}

function elderFields(ctx, elder, prefs) {
  const own = prefs.elders[elder.id] ?? {};
  return html`
    <fieldset class="field full"><legend>${elder.name}</legend>
      <label class="field">${ctx.tr("What her children call her")}<input name="nick-${elder.id}" value="${elder.form_of_address ?? ""}" maxlength="24" placeholder="${prefs.elder_nickname}" list="nickname-ideas"></label>
      <label class="field">${ctx.tr("What the grandkids call her")}<input name="kids-${elder.id}" value="${own.grandkids_call ?? ""}" maxlength="24" placeholder="${prefs.grandkids_defaults[elder.language] ?? ""}" list="nickname-ideas"></label>
      <label class="field check"><input type="checkbox" name="ring-${elder.id}" ${own.ring_app ? "checked" : ""}> ${ctx.tr("Ring her in Raag instead of a phone call")}</label>
      <label class="field">${ctx.tr("Her town, for the weather")}<input name="city-${elder.id}" value="${own.city ?? ""}" maxlength="60" placeholder="${prefs.weather_city ?? ""}"></label>
    </fieldset>`;
}

export default {
  id: "settings",
  label: "Customize",
  render(ctx) {
    const prefs = ctx.prefs();
    if (!prefs.theme_choices) return "";
    return html`
      <form class="card form-grid" data-form="settings">
        <h2>⚙️ ${ctx.tr("Customize")} <small>${ctx.tr("Names and looks for the whole family. Each phone can still pick its own theme from the ☰ menu.")}</small></h2>
        <label class="field">${ctx.tr("Assistant's name")}<input name="assistant_name" value="${prefs.assistant_name}" maxlength="24"></label>
        <label class="field">${ctx.tr("Hub title")}<input name="hub_title" value="${prefs.hub_title ?? ""}" maxlength="40" placeholder="${ctx.tr("Raag · Family Hub").replace(/^Raag · /, "")}"></label>
        ${join(ctx.members("elder").map((e) => elderFields(ctx, e, prefs)))}
        <datalist id="nickname-ideas">${join(prefs.nickname_suggestions.map((n) => html`<option value="${n}"></option>`))}</datalist>
        ${join(Object.keys(prefs.theme_choices).map((s) => themePicker(ctx, s, prefs)))}
        <div class="actions full"><button class="btn primary">${ctx.tr("Save")}</button></div>
      </form>`;
  },
  forms: {
    settings(ctx, f) {
      const text = (key) => String(f.get(key) ?? "").trim();
      const elders = ctx.members("elder");
      const body = {
        assistant_name: text("assistant_name") || null,
        hub_title: text("hub_title") || null,
        themes: Object.fromEntries(Object.keys(ctx.prefs().theme_choices).map((s) => [s, f.get(`theme-${s}`)])),
        elders: Object.fromEntries(elders.map((e) => [e.id, { grandkids_call: text(`kids-${e.id}`) || null, city: text(`city-${e.id}`) || null, ring_app: f.get(`ring-${e.id}`) === "on" }])),
      };
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/settings`, { method: "PUT", body });
        const renamed = elders.filter((e) => text(`nick-${e.id}`) !== (e.form_of_address ?? ""));
        await Promise.all(renamed.map((e) => ctx.api(`/v1/families/${ctx.familyId}/members/${e.id}`, { method: "PATCH", body: { form_of_address: text(`nick-${e.id}`) || null } })));
      }, ctx.tr("Saved."));
    },
  },
};
