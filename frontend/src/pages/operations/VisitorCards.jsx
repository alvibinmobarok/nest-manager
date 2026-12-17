// Feature 19: visitor cards and reminders for the home page.
import { useApi } from "../../lib/useApi";
import { todayISO } from "../../lib/format";
import { Async, ButtonLink, Panel, TaskRow } from "../../components/ui";
import { PassCode, VisitStatus } from "./parts";

export function GateCard() {
  const visits = useApi("/api/gate/visitors");
  return (
    <Panel title="At the gate today" actions={<ButtonLink to="/gate" variant="primary" size="sm">Open gate desk</ButtonLink>}>
      <Async state={visits}>
        {(rows) => {
          const inside = rows.filter((v) => v.status === "checked_in").length;
          const expected = rows.filter((v) => v.status === "approved").length;
          return (
            <>
              <p className="num text-[2.6rem] leading-none font-semibold">{expected}</p>
              <p className="text-sm text-ink-soft">expected, {inside} inside now</p>
              <ul className="mt-3 space-y-1.5 text-sm">
                {rows.slice(0, 4).map((v) => (
                  <li key={v.id} className="flex justify-between gap-3">
                    <span className="truncate">
                      {v.visitor_name} for {v.tenant.full_name.split(" ")[0]}
                    </span>
                    <VisitStatus visit={v} />
                  </li>
                ))}
              </ul>
            </>
          );
        }}
      </Async>
    </Panel>
  );
}


/** For tenants: today's visitors and their pass codes. Hidden when nobody is coming. */
export function VisitorsTodayCard() {
  const visits = useApi("/api/visitors", { day: todayISO() });
  const today = (visits.data ?? []).filter((v) => ["approved", "checked_in"].includes(v.status));
  if (!today.length) return null;
  return (
    <Panel title="Visitors today">
      <ul className="space-y-3">
        {today.map((v) => (
          <li key={v.id} className="flex items-center justify-between gap-3">
            <span className="text-sm">{v.visitor_name}</span>
            <PassCode code={v.pass_code} />
          </li>
        ))}
      </ul>
    </Panel>
  );
}

/** For managers: overnight guests waiting for approval. */
export function OvernightTask() {
  const pending = useApi("/api/visitors", { status: "pending" });
  return (
    <TaskRow count={pending.data?.length} to="/visitors">
      overnight guests to approve
    </TaskRow>
  );
}
