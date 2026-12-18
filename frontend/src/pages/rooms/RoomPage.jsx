// Feature 1: room details with live bed availability. Other features add
// panels to the right-hand column through the "room.sidebar" slot: the booking
// request (feature 2) and the video tour link (feature 6).
import { useState } from "react";
import { useParams } from "react-router-dom";
import { useAuth } from "../../lib/auth";
import { useApi } from "../../lib/useApi";
import { useLive } from "../../lib/realtime";
import { hasRoute, slot } from "../../lib/registry";
import { date } from "../../lib/format";
import { KeyLegend, KeyRail, KeyTag } from "../../components/KeyTag";
import { Async, ButtonLink, Facts, Money, Note, PageHeader, Panel, cx } from "../../components/ui";
import { amenity, roomType } from "./shared";

function Photos({ urls, number }) {
  const [current, setCurrent] = useState(0);
  if (!urls?.length)
    return (
      <div className="aspect-[16/9] rounded-[var(--radius-panel)] bg-line-soft grid place-items-center border border-line">
        <span className="plate text-[5rem] text-ink-soft/50">{number}</span>
      </div>
    );
  return (
    <div>
      <img src={urls[current]} alt={`Room ${number}, photo ${current + 1} of ${urls.length}`} className="w-full aspect-[16/9] object-cover rounded-[var(--radius-panel)] border border-line" />
      {urls.length > 1 && (
        <div className="flex gap-2 mt-2">
          {urls.map((u, i) => (
            <button key={u} type="button" onClick={() => setCurrent(i)} aria-label={`Show photo ${i + 1}`} className={cx("w-20 h-14 rounded-md overflow-hidden border-2", i === current ? "border-green" : "border-transparent")}>
              <img src={u} alt="" className="w-full h-full object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export default function RoomPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const room = useApi(`/api/rooms/${id}`);
  useLive({ topic: "availability", event: "changed" }, () => room.refresh(), { pollMs: 30000 });
  const staff = user.role === "owner" || user.role === "manager";
  const sidebar = slot("room.sidebar", user.role);

  return (
    <Async state={room}>
      {(r) => (
        <>
          <PageHeader
            back={staff ? { to: `/properties/${r.property_id}`, label: r.property.name } : { to: "/search", label: "Find a room" }}
            title={`${r.property.name}, room ${r.room_number}`}
            description={`Building ${r.building_name}, floor ${r.floor_number}. ${r.property.address}, ${r.property.city}.`}
            actions={staff && <ButtonLink to={`/properties/${r.property_id}`}>Open the key board</ButtonLink>}
          />
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] items-start">
            <div className="space-y-5 min-w-0">
              <Photos urls={r.photo_urls} number={r.room_number} />
              <Panel title="Beds today" actions={<KeyLegend />}>
                <KeyRail>
                  {r.beds.map((b) => (
                    <KeyTag key={b.id} number={b.bed_number} status={b.occupancy} sub={b.occupancy === "occupied" && b.occupied_until ? `to ${date(b.occupied_until, { year: undefined })}` : undefined} />
                  ))}
                </KeyRail>
              </Panel>
              <Panel title="About the room">
                <Facts
                  columns={3}
                  items={[
                    ["Rent", <span key="r"><Money value={r.monthly_rent} /> a month per bed</span>],
                    ["Type", `${roomType(r.room_type)}, ${r.capacity} ${r.capacity === 1 ? "bed" : "beds"}`],
                    ["Property", r.property.name],
                    ["Area", [r.property.area, r.property.city].filter(Boolean).join(", ")],
                    ["Manager", r.property.manager?.full_name ?? "Owner"],
                    ["Status", r.status === "active" ? "Open for booking" : r.status],
                  ]}
                />
                {r.amenities.length > 0 && (
                  <ul className="flex flex-wrap gap-1.5 mt-5">
                    {r.amenities.map((a) => (
                      <li key={a} className="rounded-full bg-green-soft text-green-deep px-3 py-0.5 text-sm">
                        {amenity(a)}
                      </li>
                    ))}
                  </ul>
                )}
                {r.description && <p className="mt-5 max-w-[68ch]">{r.description}</p>}
                {r.property.house_rules && (
                  <div className="mt-5">
                    <h3 className="font-medium">House rules</h3>
                    <p className="text-ink-soft whitespace-pre-line max-w-[68ch]">{r.property.house_rules}</p>
                  </div>
                )}
              </Panel>
            </div>
            <div className="space-y-5 lg:sticky lg:top-20 min-w-0">
              {sidebar.map(({ id: key, Component }) => (
                <Component key={key} room={r} />
              ))}
              {staff && hasRoute("/bookings") && <Note>Tenants request beds from this page. You approve requests on the Bookings page.</Note>}
            </div>
          </div>
        </>
      )}
    </Async>
  );
}
