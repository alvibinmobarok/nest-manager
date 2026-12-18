import { useState } from "react";
import { UserPlus } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { ROLE_LABELS } from "../../lib/format";
import { hasRoute } from "../../lib/registry";
import { Async, Button, Empty, Field, FormDialog, Input, PageHeader, Panel, Person, Select, Status, Table, Toolbar, useConfirm, useForm } from "../../components/ui";

const EMPTY = { full_name: "", email: "", phone: "", role: "maintenance_staff", work_property_id: "", specialty: "", shift: "", employee_code: "", password: "" };

function AddStaff({ open, onClose, properties, onCreated }) {
  const { user, config } = useAuth();
  const [form, set] = useForm(EMPTY);
  const [run, busy] = useAction();
  const roles = user.role === "owner" ? ["manager", "maintenance_staff", "gatekeeper"] : ["maintenance_staff", "gatekeeper"];

  async function submit() {
    // Never submit values left over from a different role.
    const body = { ...form, full_name: form.full_name.trim(), email: form.email.trim() };
    if (form.role !== "maintenance_staff") delete body.specialty;
    if (form.role !== "gatekeeper") delete body.shift;
    if (form.role === "manager") delete body.work_property_id;
    if (config.auth_mode !== "supabase") delete body.password;
    for (const key of Object.keys(body)) if (body[key] === "") body[key] = null;
    const out = await run(() => api.post("/api/users/staff", body), { success: (u) => `${u.full_name} can now sign in` });
    if (out.ok) {
      onCreated();
      onClose();
    }
  }

  return (
    <FormDialog open={open} onClose={onClose} title="Add a staff account" submitDisabled={form.full_name.trim().length < 2} onSubmit={submit} submitLabel="Create account" busy={Boolean(busy)}>
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label="Full name" className="sm:col-span-2">
          <Input value={form.full_name} onChange={set("full_name")} required minLength={2} />
        </Field>
        <Field label="Email">
          <Input type="email" value={form.email} onChange={set("email")} required />
        </Field>
        <Field label="Phone" optional>
          <Input type="tel" value={form.phone} onChange={set("phone")} />
        </Field>
        <Field label="Role">
          <Select value={form.role} onChange={set("role")} options={roles.map((r) => [r, ROLE_LABELS[r]])} />
        </Field>
        {form.role !== "manager" && (
          <Field label="Works at" optional>
            <Select value={form.work_property_id} onChange={set("work_property_id")} placeholder="Any property" options={(properties ?? []).map((p) => [p.id, p.name])} />
          </Field>
        )}
        {form.role === "maintenance_staff" && (
          <Field label="Speciality" optional hint="e.g. plumbing, electrical">
            <Input value={form.specialty} onChange={set("specialty")} />
          </Field>
        )}
        {form.role === "gatekeeper" && (
          <Field label="Shift" optional hint="e.g. day, night">
            <Input value={form.shift} onChange={set("shift")} />
          </Field>
        )}
        <Field label="Employee code" optional>
          <Input value={form.employee_code} onChange={set("employee_code")} />
        </Field>
        {config?.auth_mode === "supabase" && (
          <Field label="Temporary password" hint="Share it privately with the new staff member.">
            <Input type="password" value={form.password} onChange={set("password")} required minLength={8} autoComplete="new-password" />
          </Field>
        )}
      </div>
    </FormDialog>
  );
}

export default function UsersPage() {
  const { user } = useAuth();
  const [filters, set] = useForm({ role: "", q: "" });
  const users = useApi("/api/users", filters);
  // Properties arrive with feature 4; until then staff simply work at any property.
  const properties = useApi(hasRoute("/properties") ? "/api/properties" : null);
  const [adding, setAdding] = useState(false);
  const [run, busy] = useAction();
  const confirm = useConfirm();
  const propertyName = (id) => properties.data?.find((p) => p.id === id)?.name;

  async function toggle(u) {
    if (u.is_active && !(await confirm({ title: `Deactivate ${u.full_name}?`, message: "They won't be able to sign in until you activate the account again.", confirmLabel: "Deactivate", danger: true })))
      return;
    const out = await run(() => api.patch(`/api/users/${u.id}`, { is_active: !u.is_active }), { key: u.id, success: u.is_active ? "Account deactivated" : "Account activated" });
    if (out.ok) users.refresh();
  }

  return (
    <>
      <PageHeader
        title="People"
        description="Find a tenant or staff member, add staff and manage account access."
        actions={
          <Button icon={UserPlus} onClick={() => setAdding(true)}>
            Add staff
          </Button>
        }
      />
      <Panel padded={false}>
        <div className="px-5 pt-5">
          <Toolbar>
            <Field label="Role" className="w-48">
              <Select value={filters.role} onChange={set("role")} placeholder="Everyone" options={Object.entries(ROLE_LABELS)} />
            </Field>
            <Field label="Search" className="w-64">
              <Input type="search" value={filters.q} onChange={set("q")} placeholder="Name, email or phone" />
            </Field>
          </Toolbar>
        </div>
        <div className="px-5 pb-3">
          <Async state={users}>
            {(rows) => (
              <Table
                rows={rows}
                empty={<Empty title="No one matches these filters" />}
                columns={[
                  { key: "person", label: "Name", render: (u) => <Person user={u} /> },
                  { key: "role", label: "Role", render: (u) => ROLE_LABELS[u.role] ?? u.role },
                  { key: "where", label: "Works at", render: (u) => propertyName(u.work_property_id) ?? (u.specialty || u.shift || "—") },
                  { key: "status", label: "Status", render: (u) => <Status value={u.is_active ? "active" : "inactive"} /> },
                  {
                    key: "actions",
                    label: "",
                    align: "right",
                    render: (u) =>
                      u.id !== user.id && u.role !== "owner" && !(user.role === "manager" && u.role === "manager") ? (
                        <Button size="sm" variant={u.is_active ? "ghost" : "secondary"} disabled={Boolean(busy)} busy={busy === u.id} onClick={() => toggle(u)}>
                          {u.is_active ? "Deactivate" : "Activate"}
                        </Button>
                      ) : null,
                  },
                ]}
              />
            )}
          </Async>
        </div>
      </Panel>
      {adding && <AddStaff open onClose={() => setAdding(false)} properties={properties.data} onCreated={users.refresh} />}
    </>
  );
}
