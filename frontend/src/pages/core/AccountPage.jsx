import { useAuth } from "../../lib/auth";
import { hasRoute } from "../../lib/registry";
import { api } from "../../lib/api";
import { useAction } from "../../lib/useApi";
import { ROLE_LABELS, date } from "../../lib/format";
import { Button, Facts, Field, Input, Note, PageHeader, Panel, TextLink, useForm } from "../../components/ui";

export default function AccountPage() {
  const { user, setUser, config } = useAuth();
  const [form, set, setForm] = useForm({ full_name: user.full_name, phone: user.phone ?? "" });
  const [run, busy] = useAction();

  async function save(event) {
    event.preventDefault();
    const out = await run(() => api.patch("/api/auth/me", { full_name: form.full_name.trim(), phone: form.phone.trim() || null }), { success: "Your details are saved" });
    if (out.ok) {
      setUser(out.result);
      setForm({ full_name: out.result.full_name, phone: out.result.phone ?? "" });
    }
  }

  return (
    <>
      <PageHeader title="Your account" description="Your name and phone number are shown to managers and staff when they contact you." />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] items-start">
        <Panel title="Contact details">
          <form onSubmit={save} className="space-y-4 max-w-md">
            <Field label="Full name">
              <Input value={form.full_name} onChange={set("full_name")} required minLength={2} autoComplete="name" />
            </Field>
            <Field label="Phone" hint="Bangladeshi mobile number, e.g. 01712345678.">
              <Input type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" />
            </Field>
            <Button type="submit" disabled={form.full_name.trim().length < 2} busy={Boolean(busy)}>
              Save details
            </Button>
          </form>
        </Panel>
        <Panel title="Sign-in">
          <Facts
            items={[
              ["Email", user.email],
              ["Role", ROLE_LABELS[user.role] ?? user.role],
              ["Member since", date(user.created_at)],
              ["Sign-in method", config?.auth_mode === "supabase" ? "Email and password (Supabase)" : "Development demo account"],
            ]}
          />
          {user.role === "tenant" && hasRoute("/profile/tenant") && (
            <Note className="mt-5">
              Your guardian, ID and documents are on your <TextLink to="/profile/tenant">tenant profile</TextLink>.
            </Note>
          )}
        </Panel>
      </div>
    </>
  );
}
