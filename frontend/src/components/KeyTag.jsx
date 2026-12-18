// The key board: every bed is a numbered key tag hanging from a brass rail,
// like the board behind a hostel's front desk. Colour shows the bed's state;
// when a bed changes state while you watch, its tag swings on the hook.
import { useEffect, useRef, useState } from "react";
import { cx } from "./ui";

export const BED_STATES = {
  available: "Free",
  reserved: "Reserved",
  occupied: "Occupied",
  maintenance: "Under repair",
};

export function KeyTag({ number, status = "available", sub, small = false, onClick, selected = false, label, disabled }) {
  const [swing, setSwing] = useState(false);
  const previous = useRef(status);
  useEffect(() => {
    if (previous.current === status) return undefined;
    previous.current = status;
    setSwing(true);
    const timer = setTimeout(() => setSwing(false), 950);
    return () => clearTimeout(timer);
  }, [status]);

  const text = label ?? `Bed ${number}, ${BED_STATES[status]?.toLowerCase() ?? status}`;
  const className = cx("keytag", small && "keytag-sm", swing && "swing", disabled && "opacity-50");
  if (onClick) {
    return (
      <button
        type="button"
        className={className}
        data-status={status}
        data-selected={selected ? "true" : undefined}
        aria-pressed={selected}
        aria-label={text}
        title={text}
        disabled={disabled}
        onClick={onClick}
      >
        {number}
        {sub && <small>{sub}</small>}
      </button>
    );
  }
  return (
    <span className={className} data-status={status} data-selected={selected ? "true" : undefined} role="img" aria-label={text} title={text}>
      {number}
      {sub && <small aria-hidden>{sub}</small>}
    </span>
  );
}

/** The brass rail the tags hang from. */
export function KeyRail({ children, className }) {
  return <div className={cx("rail flex flex-wrap items-start gap-x-3 gap-y-6 pt-3", className)}>{children}</div>;
}

export function KeyLegend({ className }) {
  return (
    <ul className={cx("flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-soft", className)} aria-label="Key to bed colours">
      {Object.entries(BED_STATES).map(([status, text]) => (
        <li key={status} className="inline-flex items-center gap-2">
          <span className="keytag keytag-sm !h-5 !w-4 !p-0 before:!hidden after:!hidden" data-status={status} aria-hidden />
          {text}
        </li>
      ))}
    </ul>
  );
}

/** A room plate: the room number painted large, with its beds on a rail. */
export function RoomPlate({ room, onBedClick, selectedBedId, showNames = true, actions }) {
  return (
    <div className="flex gap-4 items-start py-4 border-b border-line-soft last:border-0">
      <div className="w-20 shrink-0">
        <div className="plate">{room.room_number}</div>
        <div className="text-xs text-ink-soft mt-1 leading-snug">
          {room.room_type ? room.room_type.replace(/_/g, " ") : ""}
          {room.status && room.status !== "active" ? `, ${room.status}` : ""}
        </div>
      </div>
      <div className="flex-1 min-w-0">
        <KeyRail>
          {(room.beds ?? []).map((bed) => {
            const status = bed.occupancy ?? (bed.status === "maintenance" ? "maintenance" : "available");
            const who = showNames && bed.occupant_name ? bed.occupant_name.split(" ")[0] : undefined;
            return (
              <KeyTag
                key={bed.id}
                number={bed.bed_number}
                status={status}
                sub={who}
                selected={selectedBedId === bed.id}
                onClick={onBedClick ? () => onBedClick(bed, room) : undefined}
                label={`Room ${room.room_number}, bed ${bed.bed_number}: ${BED_STATES[status]?.toLowerCase()}${bed.occupant_name ? `, ${bed.occupant_name}` : ""}`}
              />
            );
          })}
          {!room.beds?.length && <span className="text-sm text-ink-soft pt-2">No beds yet</span>}
        </KeyRail>
      </div>
      {actions && <div className="shrink-0 flex flex-col items-end gap-1">{actions}</div>}
    </div>
  );
}
