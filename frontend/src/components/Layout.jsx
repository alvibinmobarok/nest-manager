import { Component, Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { ChevronDown, ChevronRight, LogOut, Menu as MenuIcon, UserRound, X } from "lucide-react";
import { useAuth } from "../lib/auth";
import { allowed, headerWidgets, navGroups } from "../lib/registry";
import { ROLE_LABELS } from "../lib/format";
import { Avatar, Loading, Menu, cx } from "./ui";

function Brand() {
  return (
    <Link to="/" className="flex items-center gap-2.5 px-5 h-16 shrink-0" aria-label="NestManager home">
      <img src="/key-tag.svg" alt="" className="size-8 -rotate-12" />
      <span className="font-display text-[1.6rem] font-semibold tracking-[0.01em] text-paper">NestManager</span>
    </Link>
  );
}

function Sidebar({ role, open, onClose }) {
  const closeButton = useRef(null);
  useEffect(() => {
    if (open) closeButton.current?.focus();
  }, [open]);
  const groups = navGroups
    .map((g) => ({ ...g, items: g.items.filter((item) => allowed(item, role)) }))
    .filter((g) => g.items.length);
  return (
    <>
      <div className={cx("fixed inset-0 z-30 bg-ink/40 lg:hidden", open ? "block" : "hidden")} onClick={onClose} aria-hidden />
      <aside
        className={cx(
          "fixed z-40 inset-y-0 left-0 w-[16rem] bg-ink text-paper flex flex-col transition-transform duration-200",
          "lg:visible lg:sticky lg:top-0 lg:h-dvh lg:translate-x-0",
          open ? "translate-x-0" : "invisible -translate-x-full",
        )}
        id="sidebar"
        onKeyDown={(event) => { if (open && event.key === "Escape") onClose(); }}
        aria-label="Sections"
      >
        <div className="flex items-center justify-between">
          <Brand />
          <button type="button" ref={closeButton} className="lg:hidden p-2 mr-2 rounded-md hover:bg-paper/10" onClick={onClose} aria-label="Close menu">
            <X className="size-5" aria-hidden />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto pb-6" aria-label="Main">
          {groups.map((group) => (
            <div key={group.id} className="mt-6 first:mt-4">
              {group.label && <p className="px-6 pb-2 text-sm font-medium text-paper/65">{group.label}</p>}
              <ul>
                {group.items.map((item) => (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        cx(
                          "flex items-center gap-3 mx-3 px-3 py-2.5 rounded-lg text-base transition-colors",
                          isActive ? "bg-paper/[0.13] text-paper font-medium shadow-[inset_3px_0_0_var(--color-brass-bright)]" : "text-paper/85 hover:bg-paper/[0.07] hover:text-paper",
                        )
                      }
                    >
                      {item.icon && <item.icon className="size-[1.05rem] shrink-0 opacity-90" aria-hidden />}
                      {item.label}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
      </aside>
    </>
  );
}

function UserMenu({ user, onSignOut }) {
  return (
    <Menu label="Your account" button={
      <span className="flex items-center gap-2.5">
        <Avatar name={user.full_name} />
        <span className="hidden sm:block text-left leading-tight max-w-48">
          <span className="block font-semibold truncate">{user.full_name}</span>
          <span className="text-sm text-ink-soft">{ROLE_LABELS[user.role] ?? user.role}</span>
        </span>
        <ChevronDown className="hidden sm:block size-4 text-ink-soft" aria-hidden />
      </span>
    }>
      {(close) => (
        <div className="py-2">
          <div className="px-4 pb-2 border-b border-line-soft">
            <div className="font-medium">{user.full_name}</div>
            <div className="text-sm text-ink-soft">
              {ROLE_LABELS[user.role] ?? user.role}, {user.email}
            </div>
          </div>
          <Link to="/account" onClick={close} className="flex items-center gap-2.5 px-4 py-2 hover:bg-wall">
            <UserRound className="size-4" aria-hidden /> Your account
          </Link>
          <button
            type="button"
            onClick={() => {
              close();
              onSignOut();
            }}
            className="w-full flex items-center gap-2.5 px-4 py-2 hover:bg-wall text-left"
          >
            <LogOut className="size-4" aria-hidden /> Sign out
          </button>
        </div>
      )}
    </Menu>
  );
}

// One broken page (or a stale code chunk after a new deploy) shows a message
// instead of blanking the whole app. Navigating elsewhere resets it.
class PageErrorBoundary extends Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error("Page crashed:", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div role="alert" className="max-w-xl rounded-lg border border-red/40 bg-paper p-6">
        <h1 className="font-display text-2xl font-semibold text-ink">This page couldn't be shown</h1>
        <p className="mt-2 text-ink-soft">
          Something on it failed to load. Reload to try again; if it keeps happening, tell the team which page it was.
        </p>
        <p className="mt-3 text-sm text-ink-soft break-words">{String(this.state.error?.message || this.state.error)}</p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="mt-5 rounded-md bg-green px-4 py-2 font-medium text-paper hover:bg-green-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-green"
        >
          Reload the page
        </button>
      </div>
    );
  }
}

export default function Layout() {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const opener = useRef(null);
  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
  }, [location.pathname]);
  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 64rem)");
    const close = () => setOpen(false);
    desktop.addEventListener("change", close);
    return () => desktop.removeEventListener("change", close);
  }, []);
  const section = navGroups.flatMap((group) => group.items).find((item) =>
    allowed(item, user.role) && (item.to === location.pathname || (!item.end && location.pathname.startsWith(item.to + "/"))),
  );
  const label = section?.label ?? (location.pathname === "/account" ? "Your account" : "NestManager");
  useEffect(() => {
    document.title = label === "NestManager" ? label : label + " · NestManager";
    return () => { document.title = "NestManager"; };
  }, [label]);
  const group = navGroups.find((group) => group.items.includes(section));
  const widgets = headerWidgets.filter((w) => allowed(w, user.role));

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:top-2 focus:left-2 focus:bg-paper focus:px-3 focus:py-2 focus:rounded-md">
        Skip to content
      </a>
      <Sidebar role={user.role} open={open} onClose={() => { setOpen(false); requestAnimationFrame(() => opener.current?.focus()); }} />
      <div inert={open} className="min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 h-16 flex items-center gap-4 px-4 sm:px-8 bg-paper/95 backdrop-blur border-b border-line-soft">
          <button type="button" className="lg:hidden p-2 -ml-2 rounded-md hover:bg-line-soft" onClick={() => setOpen(true)} ref={opener} aria-label="Open menu" aria-controls="sidebar" aria-expanded={open}>
            <MenuIcon className="size-5" aria-hidden />
          </button>
          <div className="min-w-0 flex flex-1 items-center gap-2 font-medium">
            {group?.label && (
              <span className="hidden sm:flex items-center gap-2 text-ink-soft font-normal">
                {group.label}
                <ChevronRight className="size-4" aria-hidden />
              </span>
            )}
            <span className="truncate">{label}</span>
          </div>
          {widgets.map(({ id, Component }) => (
            <Component key={id} user={user} />
          ))}
          <UserMenu user={user} onSignOut={signOut} />
        </header>
        <main id="main" className="flex-1 w-full max-w-[78rem] mx-auto px-4 sm:px-8 pt-7 pb-16">
          <PageErrorBoundary key={location.pathname}>
            <Suspense fallback={<Loading />}>
              <Outlet />
            </Suspense>
          </PageErrorBoundary>
        </main>
      </div>
    </div>
  );
}
