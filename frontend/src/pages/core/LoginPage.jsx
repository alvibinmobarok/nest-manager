import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../lib/auth";
import { ROLE_LABELS } from "../../lib/format";
import { ChevronRight, Search, UserRoundPlus } from "lucide-react";
import { useApi } from "../../lib/useApi";
import { Avatar, Button, ErrorNote, Field, Input, Loading, Note, useForm } from "../../components/ui";

// Measure the stationary hook area so a swinging tag never moves its own hit target.
function followPointer(event) {
  if (event.pointerType === "touch") return;
  const hook = event.currentTarget;
  const { left, top, width, height } = hook.getBoundingClientRect();
  const x = event.clientX - left - width / 2;
  const y = (event.clientY - top) / height;
  const angle = -Math.atan2(x, height * Math.max(y, 0.55)) * 180 / Math.PI;
  hook.style.setProperty("--swing", Math.max(-13, Math.min(13, angle)) + "deg");
  hook.style.setProperty("--tilt", (0.65 - y) * 24 + "deg");
}

function releaseKey(event) {
  event.currentTarget.style.removeProperty("--swing");
  event.currentTarget.style.removeProperty("--tilt");
}

function Board() {
  return (
    <div className="desk-board" aria-hidden>
      {["101", "102", "201"].map((room) => (
        <div
          className="desk-hook"
          key={room}
          onPointerMove={followPointer}
          onPointerLeave={releaseKey}
          onPointerCancel={releaseKey}
        >
          <div className="desk-key">
            <span className="desk-tag">{room}</span>
            <span className="desk-ring" />
          </div>
        </div>
      ))}
    </div>
  );
}

function DemoAccounts({ onPick, busyEmail }) {
  const { data, error, reload, loading } = useApi("/api/auth/dev/users");
  const [query, setQuery] = useState("");
  if (error) return <ErrorNote error={error} onRetry={reload} />;
  if (loading) return <Loading label="Loading demo accounts" />;
  if (!Array.isArray(data)) return <ErrorNote error="Could not read the demo accounts." onRetry={reload} />;
  const active = Object.keys(ROLE_LABELS).flatMap((role) =>
    data.filter((u) => u.role === role && u.is_active),
  );
  if (!active.length)
    return <Note tone="brass">No active demo accounts. Load the demo data or create a tenant account below.</Note>;
  const search = query.trim().toLowerCase();
  const matches = active.filter((u) =>
    [u.full_name, u.email, ROLE_LABELS[u.role]].some((text) => text.toLowerCase().includes(search)),
  );

  return (
    <>
      <div className="relative mb-4">
        <Search aria-hidden className="absolute left-3 top-1/2 -translate-y-1/2 size-[18px] text-ink-soft" />
        <Input type="search" className="pl-10 py-2.5" aria-label="Search accounts" placeholder="Search by name, role or email" value={query} onChange={(e) => setQuery(e.target.value)} />
      </div>
      <ul className="grid sm:grid-cols-2 gap-2.5">
        {matches.map((u) => (
          <li key={u.id} className="min-w-0">
            <button
              type="button"
              onClick={() => onPick(u.email)}
              disabled={Boolean(busyEmail)}
              aria-busy={busyEmail === u.email}
              title={u.email}
              className="demo-account group flex items-center gap-3 w-full text-left rounded-xl border border-line-soft bg-paper p-3 hover:border-green hover:bg-green-soft/30 disabled:opacity-60"
              data-role={u.role}
            >
              <Avatar name={u.full_name} className="demo-avatar" />
              <span className="min-w-0 flex-1">
                <span className="block font-semibold truncate">{u.full_name}</span>
                <span className="block text-sm text-ink-soft truncate">{busyEmail === u.email ? "Signing in…" : ROLE_LABELS[u.role]}</span>
                <span className="sr-only">{u.email}</span>
              </span>
              <ChevronRight className="size-4 text-ink-soft/70 group-hover:text-green" aria-hidden />
            </button>
          </li>
        ))}
      </ul>
      {!matches.length && <p role="status" className="text-ink-soft">No matching accounts. Try another name, role or email.</p>}
    </>
  );
}

function DevSignIn() {
  const { signInAs, registerDev } = useAuth();
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [registrationError, setRegistrationError] = useState(null);
  const [form, set] = useForm({ full_name: "", email: "", phone: "" });

  async function pick(email) {
    setBusy(email);
    setError(null);
    try {
      await signInAs(email);
    } catch (e) {
      setError(e);
      setBusy(null);
    }
  }

  async function register(event) {
    event.preventDefault();
    setBusy("register");
    setRegistrationError(null);
    setError(null);
    try {
      await registerDev({ ...form, full_name: form.full_name.trim(), phone: form.phone.trim() || null });
    } catch (e) {
      setRegistrationError(e);
      setBusy(null);
    }
  }

  return (
    <>
      <p className="text-ink-soft mb-5">Choose a demo account to see what each role can do.</p>
      <ErrorNote error={error} className="mb-4" />
      <DemoAccounts onPick={pick} busyEmail={busy} />
      <details className="mt-6 border-t border-line-soft pt-5">
        <summary className="cursor-pointer flex items-center gap-2 text-green font-semibold hover:underline"><UserRoundPlus className="size-[18px]" aria-hidden />Create a tenant account</summary>
        <form onSubmit={register} className="grid sm:grid-cols-2 gap-3 mt-4">
          <Field label="Full name" className="sm:col-span-2">
            <Input value={form.full_name} onChange={set("full_name")} required minLength={2} autoComplete="name" />
          </Field>
          <Field label="Email">
            <Input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
          </Field>
          <Field label="Phone" optional>
            <Input type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" placeholder="01XXXXXXXXX" />
          </Field>
          <ErrorNote error={registrationError} className="sm:col-span-2" />
          <div className="sm:col-span-2">
            <Button type="submit" disabled={Boolean(busy) || form.full_name.trim().length < 2} busy={busy === "register"}>
              Create account
            </Button>
          </div>
        </form>
      </details>
    </>
  );
}

function PasswordSignIn() {
  const { signInWithPassword, signUp } = useAuth();
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [form, set] = useForm({ full_name: "", email: "", password: "" });

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      if (creating) {
        const out = await signUp(form);
        if (out.needsConfirmation) {
          setNotice("Check your email and open the confirmation link, then sign in here.");
          setCreating(false);
        }
      } else {
        await signInWithPassword(form.email, form.password);
      }
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      {notice && <Note tone="green">{notice}</Note>}
      <ErrorNote error={error} />
      {creating && (
        <Field label="Full name">
          <Input value={form.full_name} onChange={set("full_name")} required minLength={2} autoComplete="name" />
        </Field>
      )}
      <Field label="Email">
        <Input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
      </Field>
      <Field label="Password" hint={creating ? "At least 8 characters." : undefined}>
        <Input type="password" value={form.password} onChange={set("password")} required minLength={creating ? 8 : 1} autoComplete={creating ? "new-password" : "current-password"} />
      </Field>
      <Button type="submit" busy={busy} className="w-full" size="lg">
        {creating ? "Create account" : "Sign in"}
      </Button>
      <p className="text-sm text-ink-soft">
        {creating ? "Already have an account? " : "New tenant? "}
        <button type="button" className="font-medium text-green-deep underline" disabled={busy} onClick={() => { setCreating((v) => !v); setError(null); setNotice(null); }}>
          {creating ? "Sign in" : "Create an account"}
        </button>
      </p>
      <p className="text-xs text-ink-soft">Staff accounts are created by the owner or a manager.</p>
    </form>
  );
}

export default function LoginPage() {
  const { user, config } = useAuth();
  const location = useLocation();
  const target = location.state?.from && location.state.from !== "/login" ? location.state.from : "/";
  if (user) return <Navigate to={target} replace />;

  return (
    <div className="min-h-dvh grid lg:grid-cols-[43%_1fr] bg-paper">
      <div className="desk-wall text-paper lg:sticky lg:top-0 lg:h-dvh px-7 lg:px-[5vw] py-8 lg:py-12 flex flex-col justify-center">
        <div className="flex items-center gap-3">
          <img src="/key-tag.svg" alt="" className="size-10 lg:size-14 -rotate-12" />
          <p className="font-display text-5xl lg:text-[clamp(3rem,5vw,5rem)] font-semibold leading-none">NestManager</p>
        </div>
        <p className="mt-4 text-paper/80 max-w-[34ch] text-lg leading-snug">Manage rooms, residents and visitors from one front desk.</p>
        <Board />
      </div>
      <div className="px-6 sm:px-12 py-10 flex justify-center lg:items-center">
        <div className="w-full max-w-xl" data-mode={config.auth_mode}>
          <h1 className="font-display text-[2.8rem] font-semibold leading-none mb-2">Sign in</h1>
          {config.auth_mode === "supabase" ? <div className="mt-6"><PasswordSignIn /></div> : <DevSignIn />}
        </div>
      </div>
    </div>
  );
}

export { ROLE_LABELS };
