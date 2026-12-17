// #19 The gate desk: check a pass code, let the visitor in, sign them out.
import { useState } from "react";
import { DoorClosed, DoorOpen, ScanLine } from "lucide-react";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { useLive } from "../../lib/realtime";
import { date, time, todayISO } from "../../lib/format";
import { Async, Button, Empty, Facts, Field, Input, Note, PageHeader, Panel, Person, Table } from "../../components/ui";
import { VisitStatus } from "./parts";

function Actions({ visit, onDone, size = "sm" }) {
  const [run, busy] = useAction();
  async function act(kind) {
    const out = await run(() => api.post(`/api/gate/visitors/${visit.id}/${kind}`), {
      key: kind,
      success: (log) => (kind === "check-in" ? `${visit.visitor_name} let in` : log.late_exit ? `${visit.visitor_name} left after visiting hours; the manager has been told` : `${visit.visitor_name} signed out`),
    });
    if (out.ok) onDone();
  }
  if (visit.status === "approved")
    return (
      <Button size={size} icon={DoorOpen} busy={busy === "check-in"} onClick={() => act("check-in")}>
        Let in
      </Button>
    );
  if (visit.status === "checked_in")
    return (
      <Button size={size} variant="secondary" icon={DoorClosed} busy={busy === "check-out"} onClick={() => act("check-out")}>
        Sign out
      </Button>
    );
  return null;
}

export default function GatePage() {
  const [code, setCode] = useState("");
  const [found, setFound] = useState(null);
  const [q, setQ] = useState("");
  const expected = useApi("/api/gate/visitors", { q: q || undefined });
  useLive(null, () => expected.refresh(), { pollMs: 15000 });
  const [run, busy] = useAction();

  async function lookup(event) {
    event.preventDefault();
    setFound(null);
    const out = await run(() => api.post("/api/gate/lookup", { code: code.trim().toUpperCase() }));
    if (out.ok) setFound(out.result);
  }
  const refresh = async () => {
    expected.refresh();
    if (found) {
      const again = await api.post("/api/gate/lookup", { code: found.pass_code }).catch(() => null);
      setFound(again);
    }
  };

  return (
    <>
      <PageHeader title="Gate desk" description={`Visitors for ${date(todayISO(), { weekday: "long", year: undefined })}. Ask for the pass code, check the name, then let them in.`} />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] items-start">
        <Panel title="Check a pass code">
          <form onSubmit={lookup} className="flex gap-2 items-end">
            <Field label="Pass code" className="flex-1">
              <Input
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
                required
                autoFocus
                autoComplete="off"
                inputMode="text"
                className="!text-2xl font-display font-bold tracking-[0.2em] uppercase"
                placeholder="e.g. 7KQ2MX"
              />
            </Field>
            <Button type="submit" size="lg" icon={ScanLine} busy={Boolean(busy)}>
              Check
            </Button>
          </form>
          {found && (
            <div className="mt-5 border-t border-line-soft pt-5">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="font-display text-[1.9rem] leading-tight font-semibold">{found.visitor_name}</p>
                  <p className="text-ink-soft">{[found.relation, found.visitor_phone].filter(Boolean).join(", ")}</p>
                </div>
                <VisitStatus visit={found} />
              </div>
              <Facts
                className="mt-4"
                columns={2}
                items={[
                  ["Visiting", <Person key="p" user={found.tenant} sub={found.room_label ?? undefined} />],
                  ["Date", date(found.visit_date)],
                  ["Expected", found.expected_time ? found.expected_time.slice(0, 5) : "Any time in visiting hours"],
                  ["Overnight", found.overnight ? "Yes, approved" : "No"],
                ]}
              />
              {found.visit_date !== todayISO() && <Note tone="red" className="mt-4">This pass is for {date(found.visit_date)}, not today.</Note>}
              <div className="mt-5">
                <Actions visit={found} onDone={refresh} size="lg" />
              </div>
            </div>
          )}
        </Panel>
        <Panel title="Expected and inside today" padded={false} actions={<Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name or tenant" aria-label="Search visitors" className="!py-1 !w-56" />}>
          <div className="px-5 py-3">
            <Async state={expected}>
              {(rows) => (
                <Table
                  rows={rows}
                  empty={<Empty title="No visitors expected today" />}
                  columns={[
                    { key: "who", label: "Visitor", render: (v) => <><div className="font-medium">{v.visitor_name}</div><div className="text-xs text-ink-soft">{v.expected_time ? `around ${v.expected_time.slice(0, 5)}` : "any time"}{v.overnight ? ", overnight" : ""}</div></> },
                    { key: "host", label: "Visiting", render: (v) => <span className="text-sm">{v.tenant.full_name}{v.room_label ? `, ${v.room_label}` : ""}</span> },
                    { key: "status", label: "Status", render: (v) => <><VisitStatus visit={v} />{v.entry_at && <div className="text-xs text-ink-soft mt-1">in at {time(v.entry_at)}</div>}</> },
                    { key: "act", label: "", align: "right", render: (v) => <Actions visit={v} onDone={refresh} /> },
                  ]}
                />
              )}
            </Async>
          </div>
        </Panel>
      </div>
    </>
  );
}
