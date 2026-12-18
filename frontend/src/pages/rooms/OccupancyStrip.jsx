/** Bed counts as one bar split by state, in the key-tag colours. */
export function OccupancyStrip({ p }) {
  const parts = [
    ["occupied", p.occupied_beds, "occupied"],
    ["reserved", p.reserved_beds, "reserved"],
    ["available", p.available_beds, "free"],
    ["maintenance", p.maintenance_beds, "under repair"],
  ];
  const total = p.total_beds || 1;
  return (
    <div>
      <div className="flex h-3 rounded-full overflow-hidden bg-line-soft" aria-hidden>
        {parts.map(([status, n]) =>
          n ? (
            <span
              key={status}
              style={{ width: `${(n / total) * 100}%` }}
              className={{ occupied: "bg-green", reserved: "bg-brass-bright", available: "bg-paper border border-green", maintenance: "bg-slate/50" }[status]}
            />
          ) : null,
        )}
      </div>
      <p className="text-sm text-ink-soft mt-1.5">{parts.filter(([, n]) => n).map(([, n, label]) => `${n} ${label}`).join(", ") || "No beds yet"}</p>
    </div>
  );
}
