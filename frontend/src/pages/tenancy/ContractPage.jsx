// Feature 7: one contract with its terms, online signature, PDF and renewals.
// Check-in and move-out (feature 8) add their panel through the "contract.side" slot.
import { useState } from "react";
import { useParams } from "react-router-dom";
import { CalendarPlus, FileDown, PenLine } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { slot } from "../../lib/registry";
import { addMonths, date, dateTime } from "../../lib/format";
import { Async, Button, Facts, Field, FormDialog, Input, Money, Note, PageHeader, Panel, Status, Textarea, usePrompt } from "../../components/ui";
import { ContractStatus } from "./parts";

function SignPanel({ contract, onDone }) {
  const { user } = useAuth();
  const [name, setName] = useState("");
  const [agree, setAgree] = useState(false);
  const [run, busy] = useAction();
  const prompt = usePrompt();

  async function accept(event) {
    event.preventDefault();
    const out = await run(() => api.post(`/api/contracts/${contract.id}/accept`, { full_name: name }), { key: "accept", success: "Contract signed. Welcome to your new home." });
    if (out.ok) onDone();
  }
  async function decline() {
    const reason = await prompt({ title: "Decline this contract?", label: "Tell the manager why", confirmLabel: "Decline contract", danger: true });
    if (!reason) return;
    const out = await run(() => api.post(`/api/contracts/${contract.id}/decline`, { reason }), { key: "decline", success: "Contract declined" });
    if (out.ok) onDone();
  }

  return (
    <Panel title="Sign the contract" description="Typing your full name below is your signature. It's recorded with the time.">
      <form onSubmit={accept} className="space-y-4">
        <Field label="Your full name" hint={`As on your account: ${user.full_name}`}>
          <Input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
        </Field>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-1 size-4 accent-[var(--color-green)]" checked={agree} onChange={(e) => setAgree(e.target.checked)} required />I have read the terms and agree to them.
        </label>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" icon={PenLine} busy={busy === "accept"} disabled={!agree || !name.trim()}>
            Sign contract
          </Button>
          <Button variant="ghost" busy={busy === "decline"} onClick={decline}>
            Decline
          </Button>
        </div>
      </form>
    </Panel>
  );
}

function RenewalDialog({ open, onClose, contract, onDone }) {
  const [end, setEnd] = useState(addMonths(contract.end_date, 6));
  const [note, setNote] = useState("");
  const [run, busy] = useAction();
  return (
    <FormDialog
      open={open}
      onClose={onClose}
      title="Ask to renew"
      description={`Your contract ends on ${date(contract.end_date)}.`}
      submitLabel="Send renewal request"
      busy={Boolean(busy)}
      onSubmit={async () => {
        const out = await run(() => api.post(`/api/contracts/${contract.id}/renewals`, { proposed_end_date: end, note: note || null }), { success: "Renewal requested" });
        if (out.ok) onDone();
      }}
    >
      <Field label="Stay until">
        <Input type="date" value={end} min={contract.end_date} onChange={(e) => setEnd(e.target.value)} required />
      </Field>
      <Field label="Note for the manager" optional>
        <Textarea value={note} onChange={(e) => setNote(e.target.value)} />
      </Field>
    </FormDialog>
  );
}

function Renewals({ contract, staff, onChanged }) {
  const [asking, setAsking] = useState(false);
  const [deciding, setDeciding] = useState(null);
  const [rent, setRent] = useState("");
  const [run, busy] = useAction();
  const prompt = usePrompt();
  const renewals = contract.renewals ?? [];
  const pending = renewals.find((r) => r.status === "pending");
  const canAsk = !staff && contract.status === "active" && !pending;

  async function reject(r) {
    const reason = await prompt({ title: "Turn down the renewal?", label: "Reason the tenant will see", confirmLabel: "Turn down", danger: true });
    if (!reason) return;
    const out = await run(() => api.post(`/api/contracts/renewals/${r.id}/decision`, { approve: false, reason }), { success: "Renewal turned down" });
    if (out.ok) onChanged();
  }

  if (!renewals.length && !canAsk) return null;
  return (
    <Panel title="Renewal" actions={canAsk && <Button size="sm" icon={CalendarPlus} onClick={() => setAsking(true)}>Ask to renew</Button>}>
      {renewals.length ? (
        <ul className="space-y-3">
          {renewals.map((r) => (
            <li key={r.id} className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p>
                  Until <strong>{date(r.proposed_end_date)}</strong>
                  {r.new_monthly_rent ? <>, new rent <Money value={r.new_monthly_rent} /></> : null}
                </p>
                <p className="text-sm text-ink-soft">{[r.note, r.decision_reason].filter(Boolean).join(" / ") || `Asked ${dateTime(r.created_at)}`}</p>
              </div>
              {staff && r.status === "pending" ? (
                <div className="flex gap-2">
                  <Button size="sm" variant="ghost" onClick={() => reject(r)}>
                    Turn down
                  </Button>
                  <Button size="sm" onClick={() => { setRent(String(contract.monthly_rent)); setDeciding(r); }}>
                    Approve
                  </Button>
                </div>
              ) : (
                <Status value={r.status} />
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-ink-soft">You can ask to stay longer before {date(contract.end_date)}.</p>
      )}
      <RenewalDialog
        open={asking}
        onClose={() => setAsking(false)}
        contract={contract}
        onDone={() => {
          setAsking(false);
          onChanged();
        }}
      />
      <FormDialog
        open={Boolean(deciding)}
        onClose={() => setDeciding(null)}
        title="Approve the renewal"
        description={deciding ? `Extends the stay to ${date(deciding.proposed_end_date)}.` : ""}
        submitLabel="Approve renewal"
        busy={Boolean(busy)}
        onSubmit={async () => {
          const out = await run(() => api.post(`/api/contracts/renewals/${deciding.id}/decision`, { approve: true, new_monthly_rent: rent ? Number(rent) : null }), { success: "Renewal approved" });
          if (out.ok) {
            setDeciding(null);
            onChanged();
          }
        }}
      >
        <Field label="Rent from the renewal (৳ a month)" hint="Leave as it is to keep the current rent.">
          <Input type="number" min={0} step={100} value={rent} onChange={(e) => setRent(e.target.value)} />
        </Field>
      </FormDialog>
    </Panel>
  );
}

export default function ContractPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const staff = user.role !== "tenant";
  const side = slot("contract.side", user.role);
  const contract = useApi(`/api/contracts/${id}`);
  const [run, busy] = useAction();

  async function pdf() {
    const out = await run(() => api.get(`/api/contracts/${id}/pdf`), { quietError: false });
    if (out.ok && out.result?.url) window.open(out.result.url, "_blank", "noopener");
  }

  return (
    <Async state={contract}>
      {(c) => (
        <>
          <PageHeader
            back={{ to: "/contracts", label: staff ? "Contracts" : "Your contracts" }}
            title={c.bed_label}
            description={`${c.property_name}. Contract version ${c.version} for ${c.tenant.full_name}.`}
            actions={
              <>
                <ContractStatus contract={c} />
                <Button variant="secondary" icon={FileDown} busy={Boolean(busy)} onClick={pdf}>
                  Download PDF
                </Button>
              </>
            }
          />
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] items-start">
            <div className="space-y-5 min-w-0">
              <Panel title="Terms">
                <Facts
                  columns={3}
                  items={[
                    ["Starts", date(c.start_date)],
                    ["Ends", date(c.end_date)],
                    ["Days left", c.status === "active" ? c.days_left : "—"],
                    ["Rent", <Money key="r" value={c.monthly_rent} />],
                    ["Security deposit", <Money key="d" value={c.deposit_amount} />],
                    ["Notice period", `${c.notice_period_days} days`],
                  ]}
                />
                <ol className="mt-6 space-y-2 list-decimal pl-5 marker:text-ink-soft max-w-[70ch]">
                  {c.terms.split("\n").filter(Boolean).map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ol>
              </Panel>
            </div>
            <div className="space-y-5 min-w-0">
              {c.status === "pending_acceptance" && !staff && <SignPanel contract={c} onDone={contract.refresh} />}
              {c.status === "pending_acceptance" && staff && <Note tone="brass">Sent to {c.tenant.full_name}. It becomes active once they sign it.</Note>}
              {c.accepted_at && (
                <Panel title="Signature">
                  <p className="font-display text-2xl">{c.accepted_name}</p>
                  <p className="text-sm text-ink-soft">Signed online on {dateTime(c.accepted_at)}</p>
                </Panel>
              )}
              {c.decline_reason && <Note tone="red">Declined: {c.decline_reason}</Note>}
              {c.termination_reason && <Note>Ended early on {date(c.terminated_at)}: {c.termination_reason}</Note>}
              <Renewals contract={c} staff={staff} onChanged={contract.refresh} />
              {side.map(({ id: key, Component }) => (
                <Component key={key} contract={c} staff={staff} />
              ))}
            </div>
          </div>
        </>
      )}
    </Async>
  );
}
