import { Copy, Star } from "lucide-react";
import { Status, cx, useToast } from "../../components/ui";
import { VISIT_STATUS, WORK_STATUS } from "./shared";

export function WorkStatus({ order }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <Status value={order.status}>{WORK_STATUS[order.status] ?? order.status}</Status>
      {order.is_overdue && <Status value="overdue">Late</Status>}
    </span>
  );
}

/** 1 to 5 stars; read-only when onChange is missing. */
export function Stars({ value = 0, onChange, label = "Rating" }) {
  if (!onChange)
    return (
      <span className="inline-flex gap-0.5" role="img" aria-label={`${value} out of 5`}>
        {[1, 2, 3, 4, 5].map((n) => (
          <Star key={n} className={cx("size-4", n <= value ? "fill-brass-bright text-brass-bright" : "text-line")} aria-hidden />
        ))}
      </span>
    );
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex gap-1">
      {[1, 2, 3, 4, 5].map((n) => (
        <button key={n} type="button" role="radio" aria-checked={value === n} aria-label={`${n} ${n === 1 ? "star" : "stars"}`} onClick={() => onChange(n)} className="p-1 rounded-md hover:bg-brass-soft">
          <Star className={cx("size-6", n <= value ? "fill-brass-bright text-brass-bright" : "text-ink-soft/50")} aria-hidden />
        </button>
      ))}
    </div>
  );
}

export function VisitStatus({ visit }) {
  return <Status value={visit.status === "approved" ? "scheduled" : visit.status}>{VISIT_STATUS[visit.status] ?? visit.status}</Status>;
}

export function PassCode({ code }) {
  const toast = useToast();
  return (
    <button
      type="button"
      onClick={() => navigator.clipboard?.writeText(code).then(() => toast.success("Pass code copied"))}
      className="inline-flex items-center gap-2 rounded-md border border-dashed border-brass px-2.5 py-1 font-display text-xl font-bold tracking-[0.12em] text-[#6d4a06] bg-brass-soft/60"
      aria-label={`Pass code ${code.split("").join(" ")}. Copy`}
    >
      {code}
      <Copy className="size-3.5" aria-hidden />
    </button>
  );
}
