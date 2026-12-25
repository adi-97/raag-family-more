import { html, join } from "../lib.js";

const REPEATS = [
  ["once", "Once"],
  ["daily", "Every day"],
  ["weekly", "Every week"],
  ["monthly", "Every month"],
  ["yearly", "Every year"],
  ["lead", "Countdown to a due date"],
];
const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const DAY_NAMES = { mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat", sun: "Sun" };
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function hm12(hhmm) {
  const [h, m] = String(hhmm).split(":").map(Number);
  return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")} ${h >= 12 ? "pm" : "am"}`;
}

const SUFFIX = ["th", "st", "nd", "rd"];
const ordinal = (n) => `${n}${SUFFIX[((n % 100) - 20) % 10] || SUFFIX[n % 100] || SUFFIX[0]}`;
export const shortDate = (iso) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
const times = (s) => (s.times ?? [s.time]).filter(Boolean).map(hm12).join(", ");

export function describe(s = {}) {
  switch (s.type) {
    case "daily": return `Every day at ${times(s)}`;
    case "weekly": return `Every ${(s.days ?? []).map((d) => DAY_NAMES[d]).join(", ")} at ${times(s)}`;
    case "monthly": return `Every month on the ${ordinal(Number(s.day))} at ${times(s)}`;
    case "yearly": return `Every year on ${s.day} ${MONTHS[s.month - 1]} at ${times(s)}`;
    case "once": return `Once, ${shortDate(s.at)} at ${hm12(s.at.slice(11, 16))}`;
    case "lead": return `Due ${shortDate(s.due)} · reminds ${(s.offsets_days ?? []).join(", ")} days before at ${hm12(s.time)}`;
    default: return "";
  }
}

function prefill(s, today) {
  const time = s.type === "once" ? s.at?.slice(11, 16) : s.time ?? s.times?.[0] ?? "09:00";
  const year = today.slice(0, 4);
  return {
    repeat: s.type ?? "once",
    on: s.type === "once" ? s.at.slice(0, 10) : today,
    due: s.due ?? today,
    yearlyOn: s.type === "yearly" ? `${year}-${String(s.month).padStart(2, "0")}-${String(s.day).padStart(2, "0")}` : today,
    day: s.day ?? Number(today.slice(8, 10)),
    days: s.days ?? ["mon"],
    times: (s.times ?? []).join(", ") || "09:00",
    time,
  };
}

export function scheduleFields(schedule, today) {
  const v = prefill(schedule ?? {}, today);
  return html`
    <label class="field">Repeat<select name="repeat" data-sets="repeat">${join(REPEATS.map(([k, label]) => html`<option value="${k}" ${k === v.repeat ? "selected" : ""}>${label}</option>`))}</select></label>
    <label class="field" data-for-repeat="once">Date<input type="date" name="on" value="${v.on}"></label>
    <label class="field" data-for-repeat="lead">Due date<input type="date" name="due" value="${v.due}"></label>
    <label class="field" data-for-repeat="yearly">Date<input type="date" name="yearly_on" value="${v.yearlyOn}"></label>
    <label class="field" data-for-repeat="monthly">Day of month<input type="number" name="day" min="1" max="31" value="${v.day}"></label>
    <div class="field full days" data-for-repeat="weekly">Days<div class="day-picks">${join(DAYS.map((d) => html`<label class="pick"><input type="checkbox" name="days" value="${d}" ${v.days.includes(d) ? "checked" : ""}><span>${DAY_NAMES[d]}</span></label>`))}</div></div>
    <label class="field" data-for-repeat="daily">Times<input name="times" value="${v.times}" placeholder="09:00, 21:00"></label>
    <label class="field" data-for-repeat="once weekly monthly yearly lead">Time<input type="time" name="time" value="${v.time}"></label>`;
}

export const repeatOf = (schedule) => schedule?.type ?? "once";

export function readSchedule(f) {
  const time = f.get("time") || "09:00";
  switch (f.get("repeat")) {
    case "daily": return { type: "daily", times: String(f.get("times")).split(",").map((t) => t.trim()).filter(Boolean).map((t) => t.padStart(5, "0")) };
    case "weekly": return { type: "weekly", days: f.getAll("days"), times: [time] };
    case "monthly": return { type: "monthly", day: Number(f.get("day")), times: [time] };
    case "yearly": {
      const on = String(f.get("yearly_on"));
      return { type: "yearly", month: Number(on.slice(5, 7)), day: Number(on.slice(8, 10)), times: [time] };
    }
    case "lead": return { type: "lead", due: f.get("due"), offsets_days: [3, 1, 0], time };
    default: return { type: "once", at: `${f.get("on")}T${time}:00+05:30` };
  }
}
