// #7 Tenancy contracts: created from a confirmed stay, signed online by the
// tenant, renewed before they end.
import { useState } from "react";
import { Link } from "react-router-dom";
import { FilePlus2, FileText } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { date } from "../../lib/format";
import { Async, Button, Empty, Field, FormDialog, Input, Money, PageHeader, Panel, Person, Table, Tabs, Textarea, useTab } from "../../components/ui";
import { ContractStatus } from "./parts";

function CreateDialog({ allocation, onClose, onCreated }) {
  const [form, setForm] = useState({});
  const [last, setLast] = useState(null);
  const [run, busy] = useAction();
  if (allocation && allocation !== last) {
    setLast(allocation);
    setForm({ monthly_rent: allocation.monthly_rent, deposit_amount: allocation.suggested_deposit, notice_period_days: 30, extra_terms: "" });
  }
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  return (
    <FormDialog
      open={Boolean(allocation)}
      onClose={onClose}
      title="Create a contract"
      description={allocation ? `${allocation.tenant.full_name}, ${allocation.bed_label}, ${date(allocation.start_date)} to ${date(allocation.end_date)}` : ""}
      submitLabel="Create and send to tenant"
      busy={Boolean(busy)}
      onSubmit={async () => {
        const out = await run(
          () =>
            api.post("/api/contracts", {
              allocation_id: allocation.allocation_id,
              monthly_rent: Number(form.monthly_rent),
              deposit_amount: Number(form.deposit_amount),
              notice_period_days: Number(form.notice_period_days),
              extra_terms: form.extra_terms || null,
            }),
          { success: "Contract sent. The tenant can now read and sign it." },
        );
        if (out.ok) onCreated(out.result);
      }}
    >
      <div className="grid sm:grid-cols-3 gap-4">
        <Field label="Rent (৳ a month)">
          <Input type="number" min={0} step={100} value={form.monthly_rent ?? ""} onChange={set("monthly_rent")} required />
        </Field>
        <Field label="Security deposit (৳)">
          <Input type="number" min={0} step={100} value={form.deposit_amount ?? ""} onChange={set("deposit_amount")} required />
        </Field>
        <Field label="Notice period (days)">
          <Input type="number" min={0} max={180} value={form.notice_period_days ?? ""} onChange={set("notice_period_days")} required />
        </Field>
      </div>
      <Field label="Extra terms" optional hint="One term per line. Standard terms and the house rules are added for you.">
        <Textarea value={form.extra_terms ?? ""} onChange={set("extra_terms")} rows={4} />
      </Field>
    </FormDialog>
  );
}

function ContractTable({ rows, staff }) {
  return (
    <Table
      rows={rows}
      empty={<Empty icon={FileText} title="No contracts here" />}
      columns={[
        staff && { key: "tenant", label: "Tenant", render: (c) => <Person user={c.tenant} /> },
        { key: "bed", label: "Bed", render: (c) => <><Link to={`/contracts/${c.id}`} className="font-medium hover:underline">{c.bed_label}</Link><div className="text-xs text-ink-soft">{c.property_name}</div></> },
        { key: "term", label: "Term", render: (c) => <span className="text-sm">{date(c.start_date)} to {date(c.end_date)}</span> },
        { key: "rent", label: "Rent", align: "right", render: (c) => <Money value={c.monthly_rent} /> },
        { key: "status", label: "Status", render: (c) => <><ContractStatus contract={c} />{c.status === "active" && <div className="text-xs text-ink-soft mt-1">{c.days_left} days left</div>}</> },
      ].filter(Boolean)}
    />
  );
}

export default function ContractsPage() {
  const { user } = useAuth();
  const staff = user.role !== "tenant";
  const contracts = useApi("/api/contracts");
  const pending = useApi(staff ? "/api/contracts/pending-allocations" : null);
  const [tab, setTab] = useTab(staff ? "to-create" : "all");
  const [creating, setCreating] = useState(null);

  const list = contracts.data ?? [];
  const filters = {
    signing: (c) => c.status === "pending_acceptance",
    active: (c) => c.status === "active",
    ended: (c) => ["expired", "terminated", "cancelled"].includes(c.status),
    all: () => true,
  };

  if (!staff)
    return (
      <>
        <PageHeader title="Your contracts" description="Read your tenancy contract, sign it online and ask to renew before it ends." />
        <Panel padded={false}>
          <div className="px-5 py-3">
            <Async state={contracts}>{(rows) => <ContractTable rows={rows} />}</Async>
          </div>
        </Panel>
      </>
    );

  return (
    <>
      <PageHeader title="Contracts" description="Each confirmed stay needs a contract. The tenant signs it online; you can download a PDF copy at any time." />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "to-create", label: "Need a contract", count: pending.data?.length, alert: pending.data?.length > 0 },
          { id: "signing", label: "Waiting for signature", count: list.filter(filters.signing).length },
          { id: "active", label: "Active", count: list.filter(filters.active).length },
          { id: "ended", label: "Ended" },
        ]}
      />
      <Panel padded={false}>
        <div className="px-5 py-3">
          {tab === "to-create" ? (
            <Async state={pending}>
              {(rows) => (
                <Table
                  rowKey="allocation_id"
                  rows={rows}
                  empty={<Empty title="Every confirmed stay has a contract" />}
                  columns={[
                    { key: "tenant", label: "Tenant", render: (a) => <Person user={a.tenant} /> },
                    { key: "bed", label: "Bed", render: (a) => <><div className="font-medium">{a.bed_label}</div><div className="text-xs text-ink-soft">{a.property_name}</div></> },
                    { key: "term", label: "Stay", render: (a) => <span className="text-sm">{date(a.start_date)} to {date(a.end_date)}</span> },
                    { key: "rent", label: "Rent", align: "right", render: (a) => <Money value={a.monthly_rent} /> },
                    { key: "act", label: "", align: "right", render: (a) => <Button size="sm" icon={FilePlus2} onClick={() => setCreating(a)}>Create contract</Button> },
                  ]}
                />
              )}
            </Async>
          ) : (
            <Async state={contracts}>{() => <ContractTable staff rows={list.filter(filters[tab] ?? filters.all)} />}</Async>
          )}
        </div>
      </Panel>
      <CreateDialog
        allocation={creating}
        onClose={() => setCreating(null)}
        onCreated={() => {
          setCreating(null);
          pending.refresh();
          contracts.refresh();
        }}
      />
    </>
  );
}
