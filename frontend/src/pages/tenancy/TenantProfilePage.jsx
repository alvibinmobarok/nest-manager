// #9 A tenant's own profile and documents.
import { useState } from "react";
import { FileCheck2, Trash2 } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { date, humanize } from "../../lib/format";
import FilePicker from "../../components/FilePicker";
import { Async, Button, Empty, Field, Input, Note, PageHeader, Panel, Select, Status, Table, Textarea, useConfirm } from "../../components/ui";
import { DOCUMENT_TYPES, documentType } from "./shared";
import { Completeness, OpenDocument } from "./parts";

const FIELDS = ["full_name", "phone", "guardian_name", "guardian_contact", "emergency_contact", "nid_number", "date_of_birth", "occupation", "institution", "permanent_address"];

function ProfileForm({ profile, onSaved }) {
  const { setUser, user } = useAuth();
  const [form, setForm] = useState(() => Object.fromEntries(FIELDS.map((k) => [k, profile[k] ?? ""])));
  const [run, busy] = useAction();
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function save(event) {
    event.preventDefault();
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === "" ? null : v]));
    const out = await run(() => api.put("/api/tenant-profile", body), { success: "Profile saved" });
    if (out.ok) {
      onSaved(out.result);
      setUser({ ...user, full_name: out.result.full_name, phone: out.result.phone });
    }
  }

  return (
    <form onSubmit={save} className="grid sm:grid-cols-2 gap-4">
      <Field label="Full name">
        <Input value={form.full_name} onChange={set("full_name")} required minLength={2} autoComplete="name" />
      </Field>
      <Field label="Phone">
        <Input type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" />
      </Field>
      <Field label="Date of birth">
        <Input type="date" value={form.date_of_birth} onChange={set("date_of_birth")} />
      </Field>
      <Field label="NID or birth certificate number">
        <Input value={form.nid_number} onChange={set("nid_number")} inputMode="numeric" />
      </Field>
      <Field label="Occupation">
        <Input value={form.occupation} onChange={set("occupation")} placeholder="e.g. student, software engineer" />
      </Field>
      <Field label="University or workplace">
        <Input value={form.institution} onChange={set("institution")} />
      </Field>
      <Field label="Guardian's name">
        <Input value={form.guardian_name} onChange={set("guardian_name")} />
      </Field>
      <Field label="Guardian's phone">
        <Input type="tel" value={form.guardian_contact} onChange={set("guardian_contact")} />
      </Field>
      <Field label="Emergency contact" hint="Name and phone of someone to call in an emergency.">
        <Input value={form.emergency_contact} onChange={set("emergency_contact")} />
      </Field>
      <Field label="Permanent address" className="sm:col-span-2">
        <Textarea value={form.permanent_address} onChange={set("permanent_address")} rows={2} />
      </Field>
      <div className="sm:col-span-2">
        <Button type="submit" busy={Boolean(busy)}>
          Save profile
        </Button>
      </div>
    </form>
  );
}

function Documents({ profile, onChanged }) {
  const [type, setType] = useState("nid");
  const [run, busy] = useAction();
  const confirm = useConfirm();

  async function uploaded([ref]) {
    if (!ref) return;
    const out = await run(() => api.post("/api/tenant-profile/documents", { document_type: type, path: ref.path, file_name: ref.file_name, content_type: ref.content_type ?? null }), { success: "Document uploaded. The manager will check it." });
    if (out.ok) onChanged();
  }
  async function remove(doc) {
    if (!(await confirm({ title: `Delete ${doc.file_name}?`, confirmLabel: "Delete document", danger: true }))) return;
    const out = await run(() => api.del(`/api/tenant-profile/documents/${doc.id}`), { key: doc.id, success: "Document deleted" });
    if (out.ok) onChanged();
  }

  return (
    <Panel title="Documents" description="Only you and the managers can open these files.">
      <div className="flex flex-wrap items-start gap-3 mb-4">
        <Field label="Type" className="w-56">
          <Select value={type} onChange={(e) => setType(e.target.value)} options={DOCUMENT_TYPES} />
        </Field>
        <div className="pt-6">
          <FilePicker bucket="tenant-documents" value={[]} onChange={uploaded} label="Upload document" />
        </div>
      </div>
      <Table
        rows={profile.documents ?? []}
        empty={<Empty icon={FileCheck2} title="No documents yet">Upload your NID or student ID so the manager can verify you.</Empty>}
        columns={[
          { key: "type", label: "Document", render: (d) => <><div className="font-medium">{documentType(d.document_type)}</div><div className="text-xs text-ink-soft">{d.file_name}</div></> },
          { key: "date", label: "Uploaded", render: (d) => date(d.created_at) },
          { key: "status", label: "Status", render: (d) => <><Status value={d.status}>{d.status === "pending" ? "Being checked" : humanize(d.status)}</Status>{d.rejection_reason && <div className="text-xs text-red mt-1">{d.rejection_reason}</div>}</> },
          {
            key: "act",
            label: "",
            align: "right",
            render: (d) => (
              <div className="flex gap-1 justify-end">
                <OpenDocument doc={d} />
                {d.status !== "verified" && (
                  <Button size="sm" variant="ghost" icon={Trash2} busy={busy === d.id} onClick={() => remove(d)} aria-label={`Delete ${d.file_name}`} />
                )}
              </div>
            ),
          },
        ]}
      />
    </Panel>
  );
}

export default function TenantProfilePage() {
  const profile = useApi("/api/tenant-profile");
  return (
    <Async state={profile}>
      {(p) => (
        <>
          <PageHeader
            title="Your tenant profile"
            description="Managers need these details before your contract starts. They're used for emergencies and to verify who lives in the building."
            actions={<Completeness value={p.completeness} />}
          />
          {p.missing.length > 0 && (
            <Note tone="brass" className="mb-5">
              Still missing: {p.missing.map((m) => humanize(m).toLowerCase()).join(", ")}.
            </Note>
          )}
          {p.verified && <Note tone="green" className="mb-5">Your profile is verified.</Note>}
          <div className="grid gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] items-start">
            <Panel title="Your details">
              <ProfileForm profile={p} onSaved={(next) => profile.setData(next)} />
            </Panel>
            <Documents profile={p} onChanged={profile.refresh} />
          </div>
        </>
      )}
    </Async>
  );
}
