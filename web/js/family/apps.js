export const CUSTOM = "custom";

const view = (ctx) => ctx.data?.apps ?? { catalog: [], purposes: [] };
export const catalog = (ctx) => view(ctx).catalog;
export const appsFor = (ctx, purpose) => view(ctx).purposes.find((p) => p.key === purpose)?.apps ?? [];

function choose(ctx, key, purpose, fallback) {
  const picked = key && catalog(ctx).find((a) => a.key === key);
  const first = picked ?? appsFor(ctx, purpose)[0] ?? appsFor(ctx, "other")[0];
  return first ? { label: first.label, url: first.url } : fallback;
}

export function payTarget(ctx, bill) {
  if (bill.pay_url) return { label: bill.provider || "website", url: bill.pay_url };
  return choose(ctx, bill.pay_app, bill.category, { label: "Paytm", url: "https://paytm.com/" });
}

export function bookTarget(ctx, profile = {}) {
  if (profile.booking_url) return { label: profile.hospital || "clinic website", url: profile.booking_url };
  return choose(ctx, profile.booking_app, "doctor", { label: "Practo", url: "https://www.practo.com/" });
}

export const safeUrl = (url) => (/^https:\/\/[^\s<>"]+$/.test(url ?? "") ? url : null);
