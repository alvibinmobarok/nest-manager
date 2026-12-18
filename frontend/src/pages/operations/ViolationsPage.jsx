// #20 Rule violations: warnings first, then fines that go on the next bill.
import { useEffect, useState } from "react";
import { Gavel } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { date, money, todayISO } from "../../lib/format";
import { Async, Button, Empty, Field, FormDialog, Input, Money, Note, PageHeader, Panel, Person, Select, Status, Table, Textarea } from "../../components/ui";

const COMMON_RULES = ["Visitors after hours", "Noise after 11 pm", "Smoking indoors", "Unpaid damage", "Cooking in the room"];

function RecordDialog({ open, onClose, onDone }) {
  const tenants = useApi(open ? "/api/tenants" : null);
  const [form, setForm] = useState({ tenant_id: "", rule: "", description: "", occurred_on: todayISO(), action: "", fine_amount: "" });
  const [preview, setPreview] = useState(null);
  const [run, busy] = useAction();
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  useEffect(() => {
    if (!form.tenant_id || form.rule.trim().length < 3) {
      setPreview(null);
      return undefined;
    }
    const timer = setTimeout(() => {
      api.get("/api/violations/preview", { tenant_id: form.tenant_id, rule: form.rule.trim() }).then(setPreview, () => setPreview(null));
    }, 350);
    return () => clearTimeout(timer);
  }, [form.tenant_id, form.rule]);

  const action = form.action || preview?.next_action || "warning";
  async function submit() {
    const body = {
      tenant_id: form.tenant_id,
      rule: form.rule.trim(),
      description: form.description || null,
      occurred_on: form.occurred_on,
      action,
      fine_amount: action === "fine" ? Number(form.fine_amount || preview?.suggested_fine || 0) : null,
    };
    const out = await run(() => api.post("/api/violations", body), { success: (v) => (v.action === "fine" ? `Fine of ${money(v.fine_amount)} recorded; it goes on the next bill` : `Warning ${v.warning_number} recorded`) });
    if (out.ok) {
      setForm((f) => ({ ...f, rule: "", description: "", action: "", fine_amount: "" }));
      onDone();
    }
  }

  return (
    <FormDialog open={open} onClose={onClose} title="Record a rule violation" submitLabel={action === "fine" ? "Record fine" : "Record warning"} busy={Boolean(busy)} onSubmit={submit}>
      <Field label="Tenant">
        <Select value={form.tenant_id} onChange={set("tenant_id")} required placeholder="Choose a tenant" options={(tenants.data ?? []).filter((t) => t.current_stay).map((t) => [t.id, `${t.full_name}, ${t.current_stay}`])} />
      </Field>
      <Field label="Rule broken" hint="Use the same wording each time so repeat warnings are counted.">
        <Input list="common-rules" value={form.rule} onChange={set("rule")} required minLength={3} maxLength={150} />
        <datalist id="common-rules">
          {COMMON_RULES.map((r) => (
            <option key={r} value={r} />
          ))}
        </datalist>
      </Field>
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label="When">
          <Input type="date" value={form.occurred_on} onChange={set("occurred_on")} required />
        </Field>
        <Field label="Action">
          <Select value={action} onChange={set("action")} options={[["warning", "Warning"], ["fine", "Fine"]]} />
        </Field>
      </div>
      {preview && (
        <Note tone={preview.next_action === "fine" ? "red" : "brass"}>
          {preview.previous_warnings
            ? `${preview.previous_warnings} earlier ${preview.previous_warnings === 1 ? "warning" : "warnings"} for this rule.`
            : "No earlier warnings for this rule."}{" "}
          The policy says: {preview.next_action === "fine" ? `fine ${money(preview.suggested_fine)}.` : "warning."}
        </Note>
      )}
      {action === "fine" && (
        <Field label="Fine (৳)">
          <Input type="number" min={0} step={50} value={form.fine_amount || preview?.suggested_fine || ""} onChange={set("fine_amount")} required />
        </Field>
      )}
      <Field label="Details" optional>
        <Textarea value={form.description} onChange={set("description")} rows={3} />
      </Field>
    </FormDialog>
  );
}

export default function ViolationsPage() {
  const { user } = useAuth();
  const staff = user.role !== "tenant";
  const violations = useApi("/api/violations");
  const [recording, setRecording] = useState(false);

  return (
    <>
      <PageHeader
        title={staff ? "Rule violations" : "Warnings and fines"}
        description={staff ? "Repeat breaks of the same rule turn from warnings into fines automatically; fines are added to the tenant's next bill." : "Breaking a house rule gives a warning first; repeats are fined on your next bill."}
        actions={staff && <Button icon={Gavel} onClick={() => setRecording(true)}>Record violation</Button>}
      />
      <Panel padded={false}>
        <div className="px-5 py-3">
          <Async state={violations}>
            {(rows) => (
              <Table
                rows={rows}
                empty={<Empty icon={Gavel} title={staff ? "No violations recorded" : "No warnings. Thanks for keeping the house rules."} />}
                columns={[
                  staff && { key: "tenant", label: "Tenant", render: (v) => <Person user={v.tenant} sub={v.property_name} /> },
                  { key: "rule", label: "Rule", render: (v) => <><div className="font-medium">{v.rule}</div>{v.description && <div className="text-sm text-ink-soft">{v.description}</div>}</> },
                  { key: "when", label: "When", render: (v) => date(v.occurred_on) },
                  {
                    key: "action",
                    label: "Outcome",
                    render: (v) =>
                      v.action === "fine" ? (
                        <>
                          <Status value="fine">Fine</Status> <Money value={v.fine_amount} className="ml-1" />
                          <div className="text-xs text-ink-soft mt-1">{v.billed ? "on a bill" : "goes on the next bill"}</div>
                        </>
                      ) : (
                        <Status value="warning">Warning {v.warning_number}</Status>
                      ),
                  },
                ].filter(Boolean)}
              />
            )}
          </Async>
        </div>
      </Panel>
      {staff && <RecordDialog open={recording} onClose={() => setRecording(false)} onDone={() => { setRecording(false); violations.refresh(); }} />}
    </>
  );
}
