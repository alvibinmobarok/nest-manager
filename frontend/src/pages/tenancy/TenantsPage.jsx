// #9 Tenant directory for managers, with document checks.
import { Link, useParams } from "react-router-dom";
import { Check, X } from "lucide-react";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { date, humanize } from "../../lib/format";
import { Async, Button, Empty, Facts, Field, Input, Money, Note, PageHeader, Panel, Person, Select, Status, Table, Toolbar, useForm, usePrompt } from "../../components/ui";
import { documentType } from "./shared";
import { Completeness, OpenDocument } from "./parts";

export function TenantsList() {
  const [filters, set] = useForm({ q: "", verification: "" });
  const tenants = useApi("/api/tenants", filters);
  return (
    <>
      <PageHeader title="Tenants" description="Everyone with a tenant account, how complete their profile is and which documents wait for a check." />
      <Panel padded={false}>
        <div className="px-5 pt-5">
          <Toolbar>
            <Field label="Search" className="w-72">
              <Input type="search" value={filters.q} onChange={set("q")} placeholder="Name, email or phone" />
            </Field>
            <Field label="Show" className="w-56">
              <Select
                value={filters.verification}
                onChange={set("verification")}
                options={[
                  ["", "All tenants"],
                  ["pending", "Documents to check"],
                  ["unverified", "Not verified"],
                  ["verified", "Verified"],
                ]}
              />
            </Field>
          </Toolbar>
        </div>
        <div className="px-5 pb-3">
          <Async state={tenants}>
            {(rows) => (
              <Table
                rows={rows}
                empty={<Empty title="No tenants match" />}
                columns={[
                  { key: "name", label: "Tenant", render: (t) => <Link to={`/tenants/${t.id}`} className="hover:underline"><Person user={t} /></Link> },
                  { key: "stay", label: "Lives in", render: (t) => <span className="text-sm">{t.current_stay ?? <span className="text-ink-soft">No current stay</span>}</span> },
                  { key: "complete", label: "Profile", render: (t) => <Completeness value={t.completeness} /> },
                  {
                    key: "verified",
                    label: "Verification",
                    render: (t) => (t.pending_documents ? <Status value="pending">{t.pending_documents} to check</Status> : <Status value={t.verified ? "verified" : "unpaid"}>{t.verified ? "Verified" : "Not verified"}</Status>),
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

export function TenantDetail() {
  const { id } = useParams();
  const profile = useApi(`/api/tenants/${id}`);
  const [run, busy] = useAction();
  const prompt = usePrompt();

  async function verify(doc) {
    const out = await run(() => api.post(`/api/tenant-documents/${doc.id}/verify`), { key: `${doc.id}v`, success: "Document verified" });
    if (out.ok) profile.refresh();
  }
  async function reject(doc) {
    const reason = await prompt({ title: "Reject this document?", label: "What should the tenant fix?", confirmLabel: "Reject document", danger: true });
    if (!reason) return;
    const out = await run(() => api.post(`/api/tenant-documents/${doc.id}/reject`, { reason }), { key: `${doc.id}r`, success: "Document rejected; the tenant has been told" });
    if (out.ok) profile.refresh();
  }

  return (
    <Async state={profile}>
      {(p) => (
        <>
          <PageHeader back={{ to: "/tenants", label: "Tenants" }} title={p.full_name} description={`${p.email}${p.phone ? `, ${p.phone}` : ""}`} actions={<Completeness value={p.completeness} />} />
          {p.missing.length > 0 && <Note tone="brass" className="mb-5">Missing: {p.missing.map((m) => humanize(m).toLowerCase()).join(", ")}.</Note>}
          <div className="grid gap-5 lg:grid-cols-2 items-start">
            <Panel title="Details">
              <Facts
                columns={2}
                items={[
                  ["Date of birth", p.date_of_birth ? date(p.date_of_birth) : null],
                  ["NID number", p.nid_number],
                  ["Occupation", p.occupation],
                  ["University or workplace", p.institution],
                  ["Guardian", [p.guardian_name, p.guardian_contact].filter(Boolean).join(", ") || null],
                  ["Emergency contact", p.emergency_contact],
                  ["Permanent address", p.permanent_address],
                  ["Account", p.is_active ? "Active" : "Deactivated"],
                ]}
              />
            </Panel>
            <Panel title="Documents">
              <Table
                rows={p.documents ?? []}
                empty={<p className="text-ink-soft">No documents uploaded.</p>}
                columns={[
                  { key: "doc", label: "Document", render: (d) => <><div className="font-medium">{documentType(d.document_type)}</div><div className="text-xs text-ink-soft">{d.file_name}, {date(d.created_at)}</div></> },
                  { key: "status", label: "Status", render: (d) => <Status value={d.status} /> },
                  {
                    key: "act",
                    label: "",
                    align: "right",
                    render: (d) => (
                      <div className="flex gap-1 justify-end">
                        <OpenDocument doc={d} />
                        {d.status === "pending" && (
                          <>
                            <Button size="sm" variant="ghost" icon={X} busy={busy === `${d.id}r`} onClick={() => reject(d)}>
                              Reject
                            </Button>
                            <Button size="sm" icon={Check} busy={busy === `${d.id}v`} onClick={() => verify(d)}>
                              Verify
                            </Button>
                          </>
                        )}
                      </div>
                    ),
                  },
                ]}
              />
            </Panel>
            <Panel title="Stays" className="lg:col-span-2">
              <Table
                rowKey="allocation_id"
                rows={p.stays ?? []}
                empty={<p className="text-ink-soft">No stays yet.</p>}
                columns={[
                  { key: "bed", label: "Bed", render: (s) => <><div className="font-medium">{s.bed_label}</div><div className="text-xs text-ink-soft">{s.property_name}</div></> },
                  { key: "dates", label: "Dates", render: (s) => `${date(s.start_date)} to ${date(s.end_date)}` },
                  { key: "rent", label: "Rent", align: "right", render: (s) => <Money value={s.monthly_rent} /> },
                  { key: "status", label: "Status", render: (s) => <Status value={s.status} /> },
                ]}
              />
            </Panel>
          </div>
        </>
      )}
    </Async>
  );
}
