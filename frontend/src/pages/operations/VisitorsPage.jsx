// #19 Visitor pre-approval: tenants register guests and get a pass code for
// the gate; overnight stays need the manager's approval.
import { useState } from "react";
import { Check, UserPlus, X } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { date, dateTime, todayISO } from "../../lib/format";
import { Async, Button, Checkbox, Empty, Field, FormDialog, Input, Note, PageHeader, Panel, Person, Select, Table, Tabs, useConfirm, useForm, usePrompt, useTab } from "../../components/ui";
import { PassCode, VisitStatus } from "./parts";

const BLANK = { visitor_name: "", visitor_phone: "", relation: "", purpose: "", visit_date: todayISO(), expected_time: "", overnight: false };

function RegisterVisitor({ open, onClose, onDone }) {
  const [form, set, setForm] = useForm(BLANK);
  const [run, busy] = useAction();
  async function submit() {
    const body = { ...form, visitor_phone: form.visitor_phone || null, relation: form.relation || null, purpose: form.purpose || null, expected_time: form.expected_time || null };
    const out = await run(() => api.post("/api/visitors", body), {
      success: (v) => (v.status === "pending" ? "Sent to the manager for approval" : `Visitor added. Their pass code is ${v.pass_code}.`),
    });
    if (out.ok) {
      setForm(BLANK);
      onDone();
    }
  }
  return (
    <FormDialog open={open} onClose={onClose} title="Expecting a visitor?" description="Give the pass code to your visitor; the gatekeeper checks it at the door." onSubmit={submit} submitLabel="Add visitor" busy={Boolean(busy)}>
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label="Visitor's name">
          <Input value={form.visitor_name} onChange={set("visitor_name")} required minLength={2} />
        </Field>
        <Field label="Phone" optional>
          <Input type="tel" value={form.visitor_phone} onChange={set("visitor_phone")} />
        </Field>
        <Field label="Relation" optional>
          <Input value={form.relation} onChange={set("relation")} placeholder="e.g. brother, classmate" />
        </Field>
        <Field label="Purpose" optional>
          <Input value={form.purpose} onChange={set("purpose")} />
        </Field>
        <Field label="Date">
          <Input type="date" value={form.visit_date} min={todayISO()} onChange={set("visit_date")} required />
        </Field>
        <Field label="Arriving around" optional>
          <Input type="time" value={form.expected_time} onChange={set("expected_time")} />
        </Field>
      </div>
      <Checkbox label="Staying overnight (needs the manager's approval)" checked={form.overnight} onChange={set("overnight")} />
    </FormDialog>
  );
}

function TenantVisitors() {
  const visits = useApi("/api/visitors");
  const [adding, setAdding] = useState(false);
  const [run, busy] = useAction();
  const confirm = useConfirm();
  async function cancel(v) {
    if (!(await confirm({ title: `Cancel ${v.visitor_name}'s visit?`, message: "The pass code stops working.", confirmLabel: "Cancel visit", danger: true }))) return;
    const out = await run(() => api.post(`/api/visitors/${v.id}/cancel`), { key: v.id, success: "Visit cancelled" });
    if (out.ok) visits.refresh();
  }
  return (
    <>
      <PageHeader title="Visitors" description="Register guests before they arrive. Day visits are approved straight away within visiting hours." actions={<Button icon={UserPlus} onClick={() => setAdding(true)}>Add visitor</Button>} />
      <Panel padded={false}>
        <div className="px-5 py-3">
          <Async state={visits}>
            {(rows) => (
              <Table
                rows={rows}
                empty={<Empty title="No visitors registered" action={<Button icon={UserPlus} onClick={() => setAdding(true)}>Add visitor</Button>} />}
                columns={[
                  { key: "who", label: "Visitor", render: (v) => <><div className="font-medium">{v.visitor_name}</div><div className="text-xs text-ink-soft">{[v.relation, v.visitor_phone].filter(Boolean).join(", ") || "—"}</div></> },
                  { key: "when", label: "When", render: (v) => <>{date(v.visit_date)}{v.expected_time && <span className="text-ink-soft">, {v.expected_time.slice(0, 5)}</span>}{v.overnight && <div className="text-xs text-ink-soft">overnight</div>}</> },
                  { key: "code", label: "Pass code", render: (v) => (["approved", "checked_in"].includes(v.status) ? <PassCode code={v.pass_code} /> : <span className="text-ink-soft">—</span>) },
                  { key: "status", label: "Status", render: (v) => <><VisitStatus visit={v} />{v.decision_note && <div className="text-xs text-ink-soft mt-1">{v.decision_note}</div>}</> },
                  { key: "act", label: "", align: "right", render: (v) => ["pending", "approved"].includes(v.status) && <Button size="sm" variant="ghost" busy={busy === v.id} onClick={() => cancel(v)}>Cancel</Button> },
                ]}
              />
            )}
          </Async>
        </div>
      </Panel>
      <RegisterVisitor
        open={adding}
        onClose={() => setAdding(false)}
        onDone={() => {
          setAdding(false);
          visits.refresh();
        }}
      />
    </>
  );
}

function Rules({ properties }) {
  const [propertyId, setPropertyId] = useState("");
  const pid = propertyId || properties?.[0]?.id || "";
  const rule = useApi(pid ? `/api/visiting-rules/${pid}` : null);
  const [form, setForm] = useState(null);
  const [run, busy] = useAction();
  const current = form ?? rule.data;
  const set = (k) => (e) => setForm({ ...current, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  if (!pid) return null;
  return (
    <Panel title="Visiting rules" actions={<Select className="!py-1 !w-56" aria-label="Property" value={pid} onChange={(e) => { setPropertyId(e.target.value); setForm(null); }} options={(properties ?? []).map((p) => [p.id, p.name])} />}>
      <Async state={rule}>
        {() => (
          <form
            className="grid sm:grid-cols-3 gap-4"
            onSubmit={async (e) => {
              e.preventDefault();
              const { property_id: _p, ...body } = current;
              const out = await run(() => api.put(`/api/visiting-rules/${pid}`, { ...body, max_visitors_per_day: Number(body.max_visitors_per_day), max_overnight_per_month: Number(body.max_overnight_per_month) }), { success: "Visiting rules saved" });
              if (out.ok) {
                setForm(null);
                rule.refresh();
              }
            }}
          >
            <Field label="Visiting from">
              <Input type="time" value={current.visiting_start?.slice(0, 5) ?? ""} onChange={set("visiting_start")} />
            </Field>
            <Field label="Visiting until">
              <Input type="time" value={current.visiting_end?.slice(0, 5) ?? ""} onChange={set("visiting_end")} />
            </Field>
            <Field label="Visitors per tenant a day">
              <Input type="number" min={0} max={20} value={current.max_visitors_per_day ?? 0} onChange={set("max_visitors_per_day")} />
            </Field>
            <div className="flex flex-col gap-2 sm:col-span-2 pt-1">
              <Checkbox label="Overnight guests allowed" checked={Boolean(current.overnight_allowed)} onChange={set("overnight_allowed")} />
              <Checkbox label="Overnight guests need approval" checked={Boolean(current.overnight_requires_approval)} onChange={set("overnight_requires_approval")} />
            </div>
            <Field label="Overnight stays a month">
              <Input type="number" min={0} max={31} value={current.max_overnight_per_month ?? 0} onChange={set("max_overnight_per_month")} />
            </Field>
            <div className="sm:col-span-3">
              <Button type="submit" variant="secondary" busy={Boolean(busy)} disabled={!form}>
                Save rules
              </Button>
            </div>
          </form>
        )}
      </Async>
    </Panel>
  );
}

function ManagerVisitors() {
  const properties = useApi("/api/properties");
  const [tab, setTab] = useTab("pending");
  const [day, setDay] = useState(todayISO());
  const visits = useApi("/api/visitors", tab === "pending" ? { status: "pending" } : { day });
  const [run, busy] = useAction();
  const prompt = usePrompt();

  async function decide(v, approve) {
    const note = approve ? null : await prompt({ title: `Refuse ${v.visitor_name}'s overnight stay?`, label: "Reason the tenant will see", confirmLabel: "Refuse", danger: true });
    if (!approve && !note) return;
    const out = await run(() => api.post(`/api/visitors/${v.id}/decision`, { approve, note }), { key: v.id + approve, success: approve ? "Overnight stay approved" : "Overnight stay refused" });
    if (out.ok) visits.refresh();
  }

  const rows = (visits.data ?? []).filter((v) => tab !== "log" || v.entry_at);
  return (
    <>
      <PageHeader title="Visitors" description="Approve overnight stays and see who came in and out of the building." />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "pending", label: "Overnight requests" },
          { id: "day", label: "Expected" },
          { id: "log", label: "Gate log" },
        ]}
      />
      {tab !== "pending" && (
        <Field label="Day" className="w-48 mb-4">
          <Input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
        </Field>
      )}
      <Panel padded={false} className="mb-5">
        <div className="px-5 py-3">
          <Async state={visits}>
            {() => (
              <Table
                rows={rows}
                empty={<Empty title={tab === "pending" ? "No overnight requests" : "No visitors"} />}
                columns={[
                  { key: "who", label: "Visitor", render: (v) => <><div className="font-medium">{v.visitor_name}</div><div className="text-xs text-ink-soft">{[v.relation, v.visitor_phone].filter(Boolean).join(", ") || "—"}</div></> },
                  { key: "host", label: "Visiting", render: (v) => <Person user={v.tenant} sub={v.room_label ?? v.tenant.phone} /> },
                  { key: "when", label: tab === "log" ? "In and out" : "When", render: (v) => (tab === "log" ? <span className="text-sm">{dateTime(v.entry_at)}{v.exit_at ? `, left ${dateTime(v.exit_at)}` : ", still inside"}</span> : <>{date(v.visit_date)}{v.expected_time && `, ${v.expected_time.slice(0, 5)}`}{v.overnight && <div className="text-xs text-ink-soft">overnight</div>}</>) },
                  { key: "status", label: "Status", render: (v) => <VisitStatus visit={v} /> },
                  {
                    key: "act",
                    label: "",
                    align: "right",
                    render: (v) =>
                      v.status === "pending" && (
                        <div className="flex gap-2 justify-end">
                          <Button size="sm" variant="ghost" icon={X} busy={busy === `${v.id}false`} onClick={() => decide(v, false)}>
                            Refuse
                          </Button>
                          <Button size="sm" icon={Check} busy={busy === `${v.id}true`} onClick={() => decide(v, true)}>
                            Approve
                          </Button>
                        </div>
                      ),
                  },
                ]}
              />
            )}
          </Async>
        </div>
      </Panel>
      <Rules properties={properties.data} />
      {!properties.data?.length && properties.data && <Note>No properties yet.</Note>}
    </>
  );
}

export default function VisitorsPage() {
  const { user } = useAuth();
  return user.role === "tenant" ? <TenantVisitors /> : <ManagerVisitors />;
}
