// #1 Room search with map and real-time availability.
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { SearchX } from "lucide-react";
import { useApi } from "../../lib/useApi";
import { useLive } from "../../lib/realtime";
import { addDays, addMonths, todayISO } from "../../lib/format";
import { KeyRail, KeyTag } from "../../components/KeyTag";
import { Async, Button, Empty, Field, Input, Money, PageHeader, Select, cx } from "../../components/ui";
import { AMENITY_LABELS, MIN_STAY_DAYS, ROOM_TYPES, amenity, roomType } from "./shared";

const DHAKA = [23.7808, 90.4093];

function pinIcon(count, active) {
  return L.divIcon({
    className: "map-pin",
    iconSize: [34, 44],
    iconAnchor: [17, 44],
    popupAnchor: [0, -40],
    html: `<span class="keytag keytag-sm" data-status="${count ? "occupied" : "maintenance"}" data-selected="${active ? "true" : "false"}" style="width:34px;height:44px;font-size:17px">${count}</span>`,
  });
}

function FitToPins({ pins }) {
  const map = useMap();
  const key = pins.map((p) => p.id).join(",");
  useEffect(() => {
    const points = pins.map((p) => [p.latitude, p.longitude]);
    if (points.length === 1) map.setView(points[0], 15);
    else if (points.length > 1) map.fitBounds(points, { padding: [40, 40], maxZoom: 15 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return null;
}

function FocusPin({ pin }) {
  const map = useMap();
  useEffect(() => {
    if (pin) map.flyTo([pin.latitude, pin.longitude], Math.max(map.getZoom(), 15), { duration: 0.6 });
  }, [pin, map]);
  return null;
}

function ResultsMap({ results, focusId, onFocus, dates }) {
  const pins = useMemo(() => {
    const byProperty = new Map();
    for (const r of results) {
      const p = r.property;
      if (p.latitude == null || p.longitude == null) continue;
      const entry = byProperty.get(p.id) ?? { ...p, free: 0, rooms: [] };
      entry.free += r.available_count;
      entry.rooms.push(r);
      byProperty.set(p.id, entry);
    }
    return [...byProperty.values()];
  }, [results]);
  const focus = pins.find((p) => p.id === focusId);
  return (
    <MapContainer center={DHAKA} zoom={12} scrollWheelZoom className="h-full w-full" aria-label="Map of properties with free beds">
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <FitToPins pins={pins} />
      <FocusPin pin={focus} />
      {pins.map((p) => (
        <Marker key={p.id} position={[p.latitude, p.longitude]} icon={pinIcon(p.free, p.id === focusId)} eventHandlers={{ click: () => onFocus(p.id) }} title={`${p.name}: ${p.free} free beds`}>
          <Popup>
            <div className="font-display text-lg font-semibold leading-tight">{p.name}</div>
            <div className="text-xs text-ink-soft mb-2">{[p.area, p.city].filter(Boolean).join(", ")}</div>
            <ul className="space-y-1">
              {p.rooms.map((r) => (
                <li key={r.room_id}>
                  <Link className="underline" to={`/rooms/${r.room_id}?start=${dates.start_date}&end=${dates.end_date}`}>
                    Room {r.room_number}
                  </Link>
                  , {r.available_count} free
                </li>
              ))}
            </ul>
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}

function ResultRow({ result, dates, active, onFocus }) {
  return (
    <li
      className={cx("flex gap-4 p-4 rounded-[var(--radius-panel)] border bg-paper", active ? "border-green ring-2 ring-green-soft" : "border-line")}
      onMouseEnter={() => onFocus(result.property.id)}
    >
      <div className="w-28 h-24 shrink-0 rounded-[var(--radius-control)] overflow-hidden bg-line-soft grid place-items-center">
        {result.photo_url ? <img src={result.photo_url} alt="" className="w-full h-full object-cover" loading="lazy" /> : <span className="plate text-ink-soft">{result.room_number}</span>}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 className="font-display text-[1.45rem] font-semibold leading-tight">
            <Link to={`/rooms/${result.room_id}?start=${dates.start_date}&end=${dates.end_date}`} className="hover:underline">
              {result.property.name}, room {result.room_number}
            </Link>
          </h2>
          <div className="whitespace-nowrap">
            <Money value={result.monthly_rent} className="num text-xl font-semibold" />
            <span className="text-sm text-ink-soft"> a month per bed</span>
          </div>
        </div>
        <p className="text-sm text-ink-soft">
          {roomType(result.room_type)} for {result.capacity}, {[result.property.area, result.property.city].filter(Boolean).join(", ")}
        </p>
        <div className="flex flex-wrap items-end gap-x-6 gap-y-2 mt-2">
          <KeyRail className="!gap-x-2 !pt-2.5">
            {result.available_beds.map((b) => (
              <KeyTag key={b.id} small number={b.bed_number} status="available" />
            ))}
          </KeyRail>
          <span className="text-sm">
            {result.available_count} of {result.capacity} {result.capacity === 1 ? "bed" : "beds"} free
          </span>
        </div>
        {result.amenities.length > 0 && <p className="text-sm text-ink-soft mt-2">{result.amenities.slice(0, 6).map(amenity).join(", ")}</p>}
      </div>
    </li>
  );
}

export default function SearchPage() {
  const [search] = useSearchParams();
  const today = todayISO();
  const initial = {
    start_date: search.get("start") || today,
    end_date: search.get("end") || addMonths(today, 6),
    city: "",
    room_type: "",
    max_price: "",
    amenities: [],
    sort: "price_asc",
  };
  const [draft, setDraft] = useState(initial);
  const [applied, setApplied] = useState(initial);
  const [focusId, setFocusId] = useState(null);
  const cities = useApi("/api/search/cities");
  const results = useApi("/api/search/rooms", { ...applied, max_price: applied.max_price || undefined });
  useLive({ topic: "availability", event: "changed" }, () => results.refresh(), { pollMs: 30000 });

  const set = (name) => (e) => setDraft((d) => ({ ...d, [name]: e.target.value }));
  const minEnd = addDays(draft.start_date || today, MIN_STAY_DAYS);
  const toggleAmenity = (key) => {
    const next = draft.amenities.includes(key) ? draft.amenities.filter((a) => a !== key) : [...draft.amenities, key];
    setDraft((d) => ({ ...d, amenities: next }));
    setApplied((a) => ({ ...a, amenities: next }));
  };

  return (
    <>
      <PageHeader title="Find a room" description="Beds shown here are free for the whole stay you choose. The list updates when a bed is booked or released." />
      <form
        className="bg-paper border border-line rounded-[var(--radius-panel)] p-4 mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-[repeat(5,minmax(0,1fr))_auto] items-end"
        onSubmit={(e) => {
          e.preventDefault();
          setApplied(draft);
        }}
      >
        <Field label="Move in">
          <Input type="date" value={draft.start_date} min={today} onChange={set("start_date")} required />
        </Field>
        <Field label="Move out">
          <Input type="date" value={draft.end_date} min={minEnd} onChange={set("end_date")} required />
        </Field>
        <Field label="City">
          <Select value={draft.city} onChange={set("city")} placeholder="Any city" options={cities.data ?? []} />
        </Field>
        <Field label="Room type">
          <Select value={draft.room_type} onChange={set("room_type")} placeholder="Any type" options={ROOM_TYPES} />
        </Field>
        <Field label="Most per month">
          <Input type="number" min={0} step={500} inputMode="numeric" placeholder="No limit" value={draft.max_price} onChange={set("max_price")} />
        </Field>
        <Button type="submit">Show rooms</Button>
        <fieldset className="sm:col-span-2 lg:col-span-6">
          <legend className="text-sm font-medium mb-1.5">Must have</legend>
          <div className="flex flex-wrap gap-1.5">
            {Object.keys(AMENITY_LABELS).map((key) => {
              const on = draft.amenities.includes(key);
              return (
                <button
                  key={key}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggleAmenity(key)}
                  className={cx("rounded-full border px-3 py-1 text-sm", on ? "bg-green text-paper border-green" : "bg-paper border-line hover:border-ink-soft")}
                >
                  {AMENITY_LABELS[key]}
                </button>
              );
            })}
          </div>
        </fieldset>
      </form>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.85fr)] items-start">
        <div className="min-w-0">
          <div className="flex items-center justify-between gap-3 mb-3">
            <p className="text-sm text-ink-soft" aria-live="polite">
              {results.data ? `${results.data.length} ${results.data.length === 1 ? "room" : "rooms"} with free beds` : "Searching"}
            </p>
            <label className="text-sm flex items-center gap-2">
              Sort
              <Select
                className="!w-auto !py-1"
                value={applied.sort}
                onChange={(e) => {
                  setDraft((d) => ({ ...d, sort: e.target.value }));
                  setApplied((a) => ({ ...a, sort: e.target.value }));
                }}
                options={[
                  ["price_asc", "Lowest rent"],
                  ["price_desc", "Highest rent"],
                  ["most_beds", "Most free beds"],
                ]}
              />
            </label>
          </div>
          <Async state={results}>
            {(rows) =>
              rows.length ? (
                <ul className="space-y-3">
                  {rows.map((r) => (
                    <ResultRow key={r.room_id} result={r} dates={applied} active={focusId === r.property.id} onFocus={setFocusId} />
                  ))}
                </ul>
              ) : (
                <Empty icon={SearchX} title="No room has a free bed for the whole stay">
                  Try other dates, a higher rent limit or fewer must-haves. You can also join a room's waitlist from its page.
                </Empty>
              )
            }
          </Async>
        </div>
        <div className="lg:sticky lg:top-20 h-80 lg:h-[calc(100dvh-7rem)] rounded-[var(--radius-panel)] border border-line overflow-hidden order-first lg:order-none">
          <ResultsMap results={results.data ?? []} focusId={focusId} onFocus={setFocusId} dates={applied} />
        </div>
      </div>
    </>
  );
}
