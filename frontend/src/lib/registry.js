// Feature registry. Every feature ships its own manifest file,
// src/pages/<module>/<feature>.routes.jsx, and this file collects them at build
// time with import.meta.glob. Adding a feature therefore means adding files only:
// no shared file is edited, so team members never touch each other's code.
//
// A manifest's default export may contain:
//   nav:           { label, order, items: [{ to, label, icon, roles, order, end }] }
//                  (or an array of groups). Groups with the same label are merged.
//   routes:        [{ path, element, roles }]
//   publicRoutes:  [{ path, element }]                 (no sign-in needed)
//   homeCards:     [{ id, order, roles, span, Component }]
//   tasks:         [{ id, order, roles, Component }]   rows in the home "Needs your attention" list
//   headerWidgets: [{ id, order, roles, Component }]   icons in the top bar
//   slots:         { "<slot name>": [{ id, order, roles, Component }] }
//                  pieces one feature adds to another feature's page, e.g. the booking
//                  form (feature 2) on the room page (feature 1).
import { matchPath } from "react-router-dom";

const modules = import.meta.glob("../pages/*/*.routes.jsx", { eager: true });

const manifests = Object.entries(modules)
  .sort(([a], [b]) => a.localeCompare(b))
  .map(([file, mod]) => ({ id: file.split("/").slice(-2).join("/"), ...(mod.default ?? {}) }));

const byOrder = (a, b) => (a.order ?? 50) - (b.order ?? 50);

export function allowed(entry, role) {
  return !entry.roles || entry.roles.includes(role);
}

export const features = manifests.map((m) => m.id);
export const routes = manifests.flatMap((m) => m.routes ?? []);
export const publicRoutes = manifests.flatMap((m) => m.publicRoutes ?? []);
export const homeCards = manifests.flatMap((m) => m.homeCards ?? []).sort(byOrder);
export const tasks = manifests.flatMap((m) => m.tasks ?? []).sort(byOrder);
export const headerWidgets = manifests.flatMap((m) => m.headerWidgets ?? []).sort(byOrder);

const groups = new Map();
for (const manifest of manifests) {
  for (const group of [].concat(manifest.nav ?? [])) {
    const key = group.label ?? "";
    const entry = groups.get(key) ?? { id: key || "main", label: key, order: group.order ?? 50, items: [] };
    entry.order = Math.min(entry.order, group.order ?? 50);
    entry.items.push(...(group.items ?? []));
    groups.set(key, entry);
  }
}
export const navGroups = [...groups.values()].map((g) => ({ ...g, items: g.items.slice().sort(byOrder) })).sort(byOrder);

const slots = {};
for (const manifest of manifests) {
  for (const [name, entries] of Object.entries(manifest.slots ?? {})) (slots[name] ??= []).push(...entries);
}

/** The pieces other features added to the slot `name`, for this role. */
export function slot(name, role) {
  return (slots[name] ?? []).filter((entry) => allowed(entry, role)).sort(byOrder);
}

/** True when some installed feature serves `path` (so links never lead to "not found"). */
export function hasRoute(path) {
  const pathname = path.split("?")[0];
  return routes.some((r) => r.path !== "*" && matchPath({ path: r.path, end: true }, pathname));
}
