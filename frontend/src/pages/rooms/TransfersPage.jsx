// #5 Room transfer: a tenant asks to move to another free bed; the manager
// approves and the stay, contract and rent move with them.
import { useState } from "react";
import { ArrowLeftRight, Check } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { hasRoute } from "../../lib/registry";
import { addDays, date, relative, todayISO } from "../../lib/format";
import { Async, Button, ButtonLink, Empty, Facts, Field, Input, Money, Note, PageHeader, Panel, Person, Status, Table, Tabs, Textarea, cx, useConfirm, usePrompt, useTab } from "../../components/ui";
import { roomType } from "./shared";

function RentChange({ value }) {
  if (!value) return <span className="text-ink-soft">Same rent</span>;
  return <Money value={value} sign className={value > 0 ? "text-red" : "text-green-deep"} />;
}

function RequestTransfer({ onSent }) {
  const [effective, setEffective] = useState(addDays(todayISO(), 7));
  const [choice, setChoice] = useState(null);
  const [reason, setReason] = useState("");
  const options = useApi("/api/transfers/options", { effective_date: effective });
  const [run, busy] = useAction();

  async function send(event) {
    event.preventDefault();
    const out = await run(() => api.post("/api/transfers", { to_bed_id: choice, effective_date: effective, reason: reason || null }), { success: "Transfer requested" });
    if (out.ok) {
      setChoice(null);
      setReason("");
      onSent();
    }
  }

  return (
    <Panel title="Ask to move">
      <form onSubmit={send} className="space-y-4">
        <Field label="Move on" className="max-w-48">
          <Input type="date" value={effective} min={todayISO()} onChange={(e) => setEffective(e.target.value)} required />
        </Field>
        <Async state={options}>
          {(list) =>
            list.length ? (
              <fieldset>
                <legend className="text-sm font-medium mb-1.5">Free beds you can move to</legend>
                <ul className="grid sm:grid-cols-2 gap-2 max-h-80 overflow-y-auto">
                  {list.map((o) => (
                    <li key={o.bed_id}>
                      <label className={cx("flex items-start gap-3 rounded-[var(--radius-control)] border px-3 py-2 cursor-pointer", choice === o.bed_id ? "border-green bg-green-soft/50" : "border-line hover:border-ink-soft")}>
                        <input type="radio" name="bed" className="mt-1 accent-[var(--color-green)]" checked={choice === o.bed_id} onChange={() => setChoice(o.bed_id)} />
                        <span className="min-w-0">
                          <span className="block font-medium">{o.label}</span>
                          <span className="block text-sm text-ink-soft">
                            {roomType(o.room_type)}, <Money value={o.monthly_rent} /> a month, <RentChange value={o.rent_difference} />
                          </span>
                        </span>
                      </label>
                    </li>
                  ))}
                </ul>
              </fieldset>
            ) : (
              <Note>No other bed in your property is free from that date.</Note>
            )
          }
        </Async>
        <Field label="Why do you want to move?" optional>
          <Textarea value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} />
        </Field>
        <Button type="submit" icon={ArrowLeftRight} disabled={!choice} busy={Boolean(busy)}>
          Request transfer
        </Button>
      </form>
    </Panel>
  );
}

function TenantTransfers() {
  const stay = useApi("/api/transfers/my-stay");
  const transfers = useApi("/api/transfers");
  const [run, busy] = useAction();
  const confirm = useConfirm();
  const pending = transfers.data?.some((t) => t.status === "pending");

  async function cancel(t) {
    if (!(await confirm({ title: "Cancel this transfer request?", confirmLabel: "Cancel request", danger: true }))) return;
    const out = await run(() => api.post(`/api/transfers/${t.id}/cancel`), { key: t.id, success: "Transfer request cancelled" });
    if (out.ok) transfers.refresh();
  }

  return (
    <>
      <PageHeader title="Room transfer" description="Move to another free bed in the same property. Your contract and rent move with you from the date you choose." />
      <Async state={stay}>
        {(s) =>
          s ? (
            <div className="grid gap-5 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] items-start">
              <Panel title="Where you live now">
                <Facts
                  items={[
                    ["Bed", s.bed_label],
                    ["Property", s.property_name],
                    ["Stay", `${date(s.start_date)} to ${date(s.end_date)}`],
                    ["Rent", <Money key="m" value={s.monthly_rent} />],
                  ]}
                />
              </Panel>
              {pending ? <Note tone="brass">You already have a transfer request waiting for the manager.</Note> : <RequestTransfer onSent={() => { transfers.refresh(); stay.refresh(); }} />}
            </div>
          ) : (
            <Panel>
              <Empty title="You don't have a current stay" action={hasRoute("/search") && <ButtonLink to="/search" variant="primary">Find a room</ButtonLink>}>
                Transfers are for tenants who have already moved in.
              </Empty>
            </Panel>
          )
        }
      </Async>
      <Async state={transfers}>
        {(rows) =>
          rows.length > 0 && (
            <Panel title="Your requests" className="mt-5" padded={false}>
              <div className="px-5 py-3">
                <Table
                  rows={rows}
                  columns={[
                    { key: "move", label: "Move", render: (t) => <><div>From {t.from_bed}</div><div className="font-medium">to {t.to_bed}</div></> },
                    { key: "when", label: "On", render: (t) => date(t.effective_date) },
                    { key: "rent", label: "Rent change", render: (t) => <RentChange value={t.rent_difference} /> },
                    { key: "status", label: "Status", render: (t) => <><Status value={t.status} />{t.rejection_reason && <div className="text-xs text-ink-soft mt-1">{t.rejection_reason}</div>}</> },
                    { key: "act", label: "", align: "right", render: (t) => t.status === "pending" && <Button size="sm" variant="ghost" busy={busy === t.id} onClick={() => cancel(t)}>Cancel</Button> },
                  ]}
                />
              </div>
            </Panel>
          )
        }
      </Async>
    </>
  );
}

function ManagerTransfers() {
  const [tab, setTab] = useTab("pending");
  const transfers = useApi("/api/transfers");
  const [run, busy] = useAction();
  const prompt = usePrompt();
  const rows = (transfers.data ?? []).filter((t) => tab === "all" || t.status === "pending");

  async function approve(t) {
    const out = await run(() => api.post(`/api/transfers/${t.id}/approve`), { key: `${t.id}a`, success: `${t.tenant.full_name} moves to ${t.to_bed} on ${date(t.effective_date)}` });
    if (out.ok) transfers.refresh();
  }
  async function reject(t) {
    const reason = await prompt({ title: "Reject this transfer?", label: "Reason the tenant will see", confirmLabel: "Reject transfer", danger: true });
    if (!reason) return;
    const out = await run(() => api.post(`/api/transfers/${t.id}/reject`, { reason }), { key: `${t.id}r`, success: "Transfer rejected" });
    if (out.ok) transfers.refresh();
  }

  return (
    <>
      <PageHeader title="Room transfers" description="Approving moves the tenant's stay to the new bed from the chosen date and updates the contract and rent." />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "pending", label: "Waiting for you", count: transfers.data?.filter((t) => t.status === "pending").length },
          { id: "all", label: "All" },
        ]}
      />
      <Panel padded={false}>
        <div className="px-5 py-3">
          <Async state={transfers}>
            {() => (
              <Table
                rows={rows}
                empty={<Empty title="No transfer requests" />}
                columns={[
                  { key: "tenant", label: "Tenant", render: (t) => <Person user={t.tenant} /> },
                  { key: "move", label: "Move", render: (t) => <><div className="text-sm">From {t.from_bed}</div><div className="font-medium">to {t.to_bed}</div></> },
                  { key: "when", label: "On", render: (t) => date(t.effective_date) },
                  { key: "rent", label: "Rent", render: (t) => <><Money value={t.new_rent} /><div className="text-xs"><RentChange value={t.rent_difference} /></div></> },
                  { key: "reason", label: "Reason", render: (t) => <span className="text-sm text-ink-soft">{t.reason || "—"}</span> },
                  { key: "status", label: "Status", render: (t) => <><Status value={t.status} /><div className="text-xs text-ink-soft mt-1">{relative(t.decided_at ?? t.requested_at)}</div></> },
                  {
                    key: "act",
                    label: "",
                    align: "right",
                    render: (t) =>
                      t.status === "pending" && (
                        <div className="flex gap-2 justify-end">
                          <Button size="sm" variant="ghost" busy={busy === `${t.id}r`} onClick={() => reject(t)}>
                            Reject
                          </Button>
                          <Button size="sm" icon={Check} busy={busy === `${t.id}a`} onClick={() => approve(t)}>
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
    </>
  );
}

export default function TransfersPage() {
  const { user } = useAuth();
  return user.role === "tenant" ? <TenantTransfers /> : <ManagerTransfers />;
}
