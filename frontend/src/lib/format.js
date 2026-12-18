// Formatting helpers. Money is in Bangladeshi taka with lakh grouping;
// times are shown in Dhaka time (UTC+6, no daylight saving).

export const TIMEZONE = "Asia/Dhaka";
const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

export function money(value, { sign = false } = {}) {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  if (Number.isNaN(n)) return "—";
  const digits = Number.isInteger(Math.round(n * 100) / 100) ? 0 : 2;
  const text = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: 2,
  }).format(Math.abs(n));
  const prefix = n < 0 ? "−" : sign && n > 0 ? "+" : "";
  return `${prefix}৳${text}`;
}

export function number(value) {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 }).format(value);
}

/** The API sends rates as percentages (0–100). */
export function percent(value, digits = 0) {
  if (value === null || value === undefined) return "—";
  return `${Number(value).toFixed(digits)}%`;
}

function toDate(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  if (DATE_ONLY.test(value)) return new Date(`${value}T00:00:00Z`);
  return new Date(value);
}

export function date(value, options = {}) {
  const d = toDate(value);
  if (!d || Number.isNaN(d.getTime())) return "—";
  const timeZone = typeof value === "string" && DATE_ONLY.test(value) ? "UTC" : TIMEZONE;
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone, ...options }).format(d);
}

export function shortDate(value) {
  return date(value, { year: undefined });
}

export function dateTime(value) {
  const d = toDate(value);
  if (!d || Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: TIMEZONE,
  }).format(d);
}

export function time(value) {
  const d = toDate(value);
  if (!d || Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: TIMEZONE }).format(d);
}

export function monthLabel(value, long = false) {
  const d = toDate(typeof value === "string" && value.length === 7 ? `${value}-01` : value);
  if (!d) return "—";
  return new Intl.DateTimeFormat("en-GB", { month: long ? "long" : "short", year: "numeric", timeZone: "UTC" }).format(d);
}

export function relative(value) {
  const d = toDate(value);
  if (!d) return "—";
  const seconds = Math.round((Date.now() - d.getTime()) / 1000);
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days === 1) return "yesterday";
  if (days < 7) return `${days} days ago`;
  return shortDate(value);
}

/** Today's date in Dhaka as YYYY-MM-DD. */
export function todayISO() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: TIMEZONE }).format(new Date());
}

export function addDays(iso, days) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function addMonths(iso, months) {
  const d = new Date(`${iso}T00:00:00Z`);
  const day = d.getUTCDate();
  d.setUTCDate(1);
  d.setUTCMonth(d.getUTCMonth() + months);
  const last = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
  d.setUTCDate(Math.min(day, last));
  return d.toISOString().slice(0, 10);
}

export function monthStart(iso = todayISO()) {
  return `${iso.slice(0, 7)}-01`;
}

/** "YYYY-MM-DDTHH:mm" for <input type="datetime-local">, in Dhaka time. */
export function toLocalInput(value) {
  const d = toDate(value);
  if (!d) return "";
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: TIMEZONE,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(d)
      .map((p) => [p.type, p.value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

/** Reads a datetime-local value as Dhaka time and returns an ISO string. */
export function fromLocalInput(value) {
  if (!value) return null;
  return `${value.length === 16 ? `${value}:00` : value}+06:00`;
}

export function humanize(value) {
  if (!value) return "";
  const text = String(value).replace(/[_.]+/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const ROLE_LABELS = {
  owner: "Owner",
  manager: "Manager",
  tenant: "Tenant",
  maintenance_staff: "Maintenance staff",
  gatekeeper: "Gatekeeper",
};

export function initials(name = "") {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
}
