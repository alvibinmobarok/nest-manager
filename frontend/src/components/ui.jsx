// Shared interface kit. Pages build from these pieces so the whole app
// keeps one quiet, consistent voice; the key board (KeyTag.jsx) is the only
// loud element.
import { createContext, forwardRef, useCallback, useContext, useEffect, useId, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, ChevronLeft, Inbox, Loader2, X } from "lucide-react";
import { date as fmtDate, dateTime as fmtDateTime, humanize, initials, money as fmtMoney } from "../lib/format";

export function cx(...classes) {
  return classes.filter(Boolean).join(" ");
}

/* ------------------------------------------------------------------ buttons */

const VARIANTS = {
  primary: "bg-green text-paper border-green hover:bg-green-deep hover:border-green-deep",
  secondary: "bg-paper text-ink border-line hover:border-ink-soft",
  ghost: "bg-transparent text-ink border-transparent hover:bg-line-soft",
  danger: "bg-paper text-red border-red/45 hover:bg-red-soft",
  "danger-solid": "bg-red text-paper border-red hover:brightness-95",
};
const SIZES = {
  sm: "h-8 px-3 text-sm gap-1.5",
  md: "h-10 px-4 gap-2",
  lg: "h-12 px-5 text-[1.02rem] gap-2",
};
const buttonBase =
  "inline-flex items-center justify-center border rounded-[var(--radius-control)] font-medium whitespace-nowrap transition-colors disabled:opacity-55 disabled:cursor-not-allowed";

export const Button = forwardRef(function Button(
  { variant = "primary", size = "md", icon: Icon, busy = false, className, children, type = "button", disabled, ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={busy || disabled}
      aria-busy={busy || undefined}
      className={cx(buttonBase, VARIANTS[variant], SIZES[size], className)}
      {...props}
    >
      {busy ? <Loader2 className="size-4 animate-spin" aria-hidden /> : Icon ? <Icon className="size-4 shrink-0" aria-hidden /> : null}
      {children}
    </button>
  );
});

export function ButtonLink({ to, variant = "secondary", size = "md", icon: Icon, className, children, ...props }) {
  const external = typeof to === "string" && /^https?:/.test(to);
  const classes = cx(buttonBase, VARIANTS[variant], SIZES[size], className);
  const content = (
    <>
      {Icon ? <Icon className="size-4 shrink-0" aria-hidden /> : null}
      {children}
    </>
  );
  if (external)
    return (
      <a href={to} className={classes} target="_blank" rel="noreferrer" {...props}>
        {content}
      </a>
    );
  return (
    <Link to={to} className={classes} {...props}>
      {content}
    </Link>
  );
}

export function TextLink({ to, children, className }) {
  return (
    <Link to={to} className={cx("font-medium text-green-deep underline decoration-green/35 underline-offset-3 hover:decoration-green", className)}>
      {children}
    </Link>
  );
}

/* ------------------------------------------------------------------- forms */

export function Field({ label, hint, error, children, className, optional }) {
  return (
    <label className={cx("block", className)}>
      <span className="block text-sm font-medium mb-1">
        {label}
        {optional && <span className="font-normal text-ink-soft"> (optional)</span>}
      </span>
      {children}
      {hint && !error && <span className="block text-xs text-ink-soft mt-1">{hint}</span>}
      {error && <span className="block text-xs text-red mt-1">{error}</span>}
    </label>
  );
}

export const Input = forwardRef(function Input({ className, ...props }, ref) {
  return <input ref={ref} className={cx("control", className)} {...props} />;
});

export const Textarea = forwardRef(function Textarea({ className, rows = 3, ...props }, ref) {
  return <textarea ref={ref} rows={rows} className={cx("control resize-y", className)} {...props} />;
});

function optionPair(option) {
  if (Array.isArray(option)) return option;
  if (option && typeof option === "object") return [option.value, option.label];
  return [option, humanize(option)];
}

export const Select = forwardRef(function Select({ className, options = [], placeholder, children, ...props }, ref) {
  return (
    <select ref={ref} className={cx("control pr-8", className)} {...props}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((option) => {
        const [value, label] = optionPair(option);
        return (
          <option key={String(value)} value={value}>
            {label}
          </option>
        );
      })}
      {children}
    </select>
  );
});

export function Checkbox({ label, className, ...props }) {
  return (
    <label className={cx("inline-flex items-center gap-2 cursor-pointer select-none", className)}>
      <input type="checkbox" className="size-4 accent-[var(--color-green)]" {...props} />
      <span>{label}</span>
    </label>
  );
}

/** Keeps form state in one object: const [form, set, setForm] = useForm({...}). */
export function useForm(initial) {
  const [form, setForm] = useState(initial);
  const set = useCallback(
    (name) => (event) => {
      const target = event?.target;
      const value = target ? (target.type === "checkbox" ? target.checked : target.value) : event;
      setForm((f) => ({ ...f, [name]: value }));
    },
    [],
  );
  return [form, set, setForm];
}

/* ----------------------------------------------------------------- layout */

export function PageHeader({ title, description, actions, back }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 mb-6">
      <div className="min-w-0">
        {back && (
          <Link to={back.to} className="inline-flex items-center gap-1 text-sm text-ink-soft hover:text-ink mb-1">
            <ChevronLeft className="size-4" aria-hidden />
            {back.label}
          </Link>
        )}
        <h1 className="font-display text-[2.35rem] sm:text-[2.6rem] leading-[1.02] font-semibold tracking-[0.005em]">{title}</h1>
        {description && <p className="text-ink-soft mt-1.5 max-w-[68ch]">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Panel({ title, description, actions, children, className, bodyClassName, padded = true, id }) {
  return (
    <section id={id} className={cx("bg-paper border border-line rounded-[var(--radius-panel)] min-w-0 wrap-anywhere", className)}>
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4 pb-3 border-b border-line-soft">
          <div className="min-w-0">
            {title && <h2 className="font-display text-[1.4rem] leading-tight font-semibold">{title}</h2>}
            {description && <p className="text-sm text-ink-soft mt-0.5">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={cx(padded && "p-5", bodyClassName)}>{children}</div>
    </section>
  );
}

export function Toolbar({ children, className }) {
  return <div className={cx("flex flex-wrap items-end gap-3 mb-4", className)}>{children}</div>;
}

/** Label/value pairs. items: [[label, value], ...] */
export function Facts({ items, className, columns = 1 }) {
  return (
    <dl className={cx("grid gap-x-8 gap-y-3", columns === 2 && "sm:grid-cols-2", columns === 3 && "sm:grid-cols-3", className)}>
      {items
        .filter(Boolean)
        .map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="text-xs text-ink-soft">{label}</dt>
            <dd className="mt-0.5 break-words">{value ?? "—"}</dd>
          </div>
        ))}
    </dl>
  );
}

/** A row of ledger figures divided by rules (used for money and counts). */
export function Ledger({ items, className }) {
  return (
    <div className={cx("bg-paper border border-line rounded-[var(--radius-panel)] grid grid-cols-2 md:grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))]", className)}>
      {items.filter(Boolean).map((item) => (
        <div key={item.label} className="px-5 py-4 border-line-soft border-b md:border-b-0 md:border-r last:border-r-0 min-w-0">
          <div className="text-sm text-ink-soft">{item.label}</div>
          <div className={cx("num text-[2rem] leading-tight font-semibold mt-0.5", item.tone === "red" && "text-red", item.tone === "green" && "text-green-deep", item.tone === "brass" && "text-brass")}>
            {item.value}
          </div>
          {item.note && <div className="text-xs text-ink-soft mt-0.5">{item.note}</div>}
        </div>
      ))}
    </div>
  );
}

/* --------------------------------------------------------------- display */

const TONES = {
  green: "bg-green-soft text-green-deep",
  brass: "bg-brass-soft text-[#6d4a06]",
  red: "bg-red-soft text-red",
  slate: "bg-slate-soft text-slate",
  ink: "bg-ink text-paper",
};

const STATUS_TONE = {
  paid: "green", approved: "green", confirmed: "green", active: "green", accepted: "green", resolved: "green",
  completed: "green", verified: "green", available: "green", succeeded: "green", success: "green", inside: "green",
  checked_in: "green", refunded: "green", settled: "green", good: "green", subscribed: "green", renewed: "green",
  approved_auto: "green", low: "slate", normal: "slate", warning: "brass",
  pending: "brass", requested: "brass", pending_acceptance: "brass", offered: "brass", partially_paid: "brass",
  partial: "brass", issued: "brass", unpaid: "brass", assigned: "brass", in_progress: "brass", waiting: "brass", reserved: "brass",
  expiring: "brass", expiring_soon: "brass", open: "brass", scheduled: "brass", processing: "brass", fair: "brass",
  held: "brass", responded: "brass", medium: "brass", collected: "brass", initiated: "brass",
  overdue: "red", rejected: "red", declined: "red", failed: "red", urgent: "red", escalated: "red", damaged: "red",
  missing: "red", denied: "red", reopened: "red", high: "red", fine: "red", late: "red",
  cancelled: "slate", expired: "slate", void: "slate", missed: "slate", terminated: "slate", maintenance: "slate",
  left: "slate", ended: "slate", closed: "slate", inactive: "slate", checked_out: "slate", withdrawn: "slate", draft: "slate",
};

export function Status({ value, tone, children, className }) {
  const t = tone || STATUS_TONE[value] || "slate";
  return (
    <span className={cx("inline-flex items-center rounded-full px-2.5 py-[0.18rem] text-xs font-semibold whitespace-nowrap", TONES[t], className)}>
      {children ?? humanize(value)}
    </span>
  );
}

export function Money({ value, className, sign }) {
  return <span className={cx("tabular-nums whitespace-nowrap", className)}>{fmtMoney(value, { sign })}</span>;
}

export function When({ value, time = false }) {
  if (!value) return <span className="text-ink-soft">—</span>;
  return (
    <time dateTime={value} className="whitespace-nowrap">
      {time ? fmtDateTime(value) : fmtDate(value)}
    </time>
  );
}

export function Avatar({ name, size = "md", className }) {
  const sizes = { sm: "size-7 text-xs", md: "size-9 text-sm", lg: "size-12 text-base" };
  return (
    <span aria-hidden className={cx("inline-flex items-center justify-center rounded-full font-semibold shrink-0", sizes[size], className ?? "bg-green-soft text-green-deep")}>
      {initials(name) || "?"}
    </span>
  );
}

export function Person({ user, sub }) {
  if (!user) return <span className="text-ink-soft">—</span>;
  return (
    <span className="inline-flex items-center gap-2.5 min-w-0">
      <Avatar name={user.full_name} size="sm" />
      <span className="min-w-0">
        <span className="block font-medium truncate">{user.full_name}</span>
        {sub !== false && <span className="block text-xs text-ink-soft truncate">{sub ?? user.phone ?? user.email}</span>}
      </span>
    </span>
  );
}

export function Table({ columns, rows, rowKey = "id", empty, className, caption }) {
  if (!rows?.length) return empty ?? null;
  return (
    <div className={cx("overflow-x-auto", className)}>
      <table className="w-full text-left border-collapse">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="border-b border-line">
            {columns.map((c) => (
              <th key={c.key} scope="col" className={cx("py-2 pr-4 last:pr-0 text-xs font-semibold text-ink-soft whitespace-nowrap", c.align === "right" && "text-right", c.className)}>
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row[rowKey] ?? index} className="border-b border-line-soft last:border-0">
              {columns.map((c) => (
                <td key={c.key} className={cx("py-2.5 pr-4 last:pr-0 align-top", c.align === "right" && "text-right", c.className)}>
                  {c.render ? c.render(row) : row[c.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Empty({ title, children, action, icon: Icon = Inbox, className }) {
  return (
    <div className={cx("py-10 px-4 text-center", className)}>
      <Icon className="size-7 mx-auto text-ink-soft/70" aria-hidden />
      <p className="font-medium mt-2">{title}</p>
      {children && <p className="text-sm text-ink-soft mt-1 max-w-[52ch] mx-auto">{children}</p>}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

export function ErrorNote({ error, onRetry, className }) {
  if (!error) return null;
  return (
    <div role="alert" className={cx("flex items-start gap-3 rounded-[var(--radius-control)] border border-red/30 bg-red-soft/60 px-4 py-3 text-sm", className)}>
      <AlertTriangle className="size-4 mt-0.5 text-red shrink-0" aria-hidden />
      <div className="flex-1">{error.message || String(error)}</div>
      {onRetry && (
        <button type="button" className="font-medium underline" onClick={() => onRetry()}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Note({ children, tone = "slate", className, icon: Icon }) {
  const tones = {
    slate: "border-line bg-wall/70",
    brass: "border-brass/35 bg-brass-soft/60",
    green: "border-green/30 bg-green-soft/60",
    red: "border-red/30 bg-red-soft/60",
  };
  return (
    <div className={cx("flex items-start gap-3 rounded-[var(--radius-control)] border px-4 py-3 text-sm", tones[tone], className)}>
      {Icon && <Icon className="size-4 mt-0.5 shrink-0" aria-hidden />}
      <div className="flex-1 min-w-0">{children}</div>
    </div>
  );
}

export function Loading({ label = "Loading", className }) {
  return (
    <div className={cx("py-10 flex justify-center text-ink-soft", className)} role="status">
      <Loader2 className="size-5 animate-spin" aria-hidden />
      <span className="sr-only">{label}</span>
    </div>
  );
}

/** Renders loading / error / data from a useApi() result. */
export function Async({ state, children }) {
  if (state.error && state.data === undefined) return <ErrorNote error={state.error} onRetry={state.reload} />;
  if (state.data === undefined) return <Loading />;
  return children(state.data);
}

/** One line in the home page's "Needs your attention" list. */
export function TaskRow({ count, to, children, urgent = false }) {
  const loading = count === undefined || count === null;
  return (
    <li className="flex items-center gap-3">
      <span className={cx("num text-2xl font-semibold min-w-10 h-10 grid place-items-center rounded-lg bg-brass-soft/60 tabular-nums", loading || !count ? "text-ink-soft/50" : urgent ? "text-red" : "text-ink")}>{loading ? "·" : count}</span>
      {count ? (
        <Link to={to} className="hover:underline">
          {children}
        </Link>
      ) : (
        <span className="text-ink-soft">{children}</span>
      )}
    </li>
  );
}

/* --------------------------------------------------------------- tabs */

export function Tabs({ tabs, value, onChange, className }) {
  return (
    <div role="tablist" className={cx("flex gap-1 border-b border-line mb-5 overflow-x-auto", className)}>
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={value === tab.id}
          onClick={() => onChange(tab.id)}
          className={cx(
            "px-3.5 py-2 -mb-px border-b-2 font-medium whitespace-nowrap",
            value === tab.id ? "border-green text-ink" : "border-transparent text-ink-soft hover:text-ink",
          )}
        >
          {tab.label}
          {tab.count !== undefined && tab.count !== null && (
            <span className={cx("ml-1.5 rounded-full px-1.5 text-xs tabular-nums", tab.alert ? "bg-red text-paper" : "bg-line-soft text-ink-soft")}>{tab.count}</span>
          )}
        </button>
      ))}
    </div>
  );
}

/** Tab state kept in ?tab= so links (and notifications) can open a tab. */
export function useTab(defaultTab, param = "tab") {
  const [search, setSearch] = useSearchParams();
  const value = search.get(param) || defaultTab;
  const change = useCallback(
    (next) => {
      setSearch(
        (prev) => {
          const copy = new URLSearchParams(prev);
          if (next === defaultTab) copy.delete(param);
          else copy.set(param, next);
          return copy;
        },
        { replace: true },
      );
    },
    [defaultTab, param, setSearch],
  );
  return [value, change];
}

/* ------------------------------------------------------------- dialogs */

export function Dialog({ open, onClose, title, description, children, footer, wide = false }) {
  const ref = useRef(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      className="sheet"
      style={wide ? { width: "min(54rem, calc(100vw - 2rem))" } : undefined}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose?.();
      }}
      onClick={(event) => {
        if (event.target === ref.current) onClose?.();
      }}
    >
      {open && (
        <div className="flex flex-col max-h-[calc(100dvh-3rem)]">
          <header className="flex items-start justify-between gap-4 px-5 pt-4 pb-3 border-b border-line-soft">
            <div>
              <h2 id={titleId} className="font-display text-[1.6rem] leading-tight font-semibold">
                {title}
              </h2>
              {description && <p className="text-sm text-ink-soft mt-0.5">{description}</p>}
            </div>
            <button type="button" onClick={onClose} className="p-1 -mr-1 rounded-md hover:bg-line-soft" aria-label="Close">
              <X className="size-5" aria-hidden />
            </button>
          </header>
          {children}
          {footer && <footer className="flex flex-wrap justify-end gap-2 px-5 py-3 border-t border-line-soft">{footer}</footer>}
        </div>
      )}
    </dialog>
  );
}

/** A dialog that wraps a form, so Enter submits and the browser validates. */
export function FormDialog({ open, onClose, title, description, onSubmit, submitLabel = "Save", busy, children, wide, danger = false, submitDisabled }) {
  return (
    <Dialog open={open} onClose={onClose} title={title} description={description} wide={wide}>
      <form
        className="flex flex-col min-h-0"
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit?.(event);
        }}
      >
        <div className="p-5 overflow-y-auto space-y-4">{children}</div>
        <footer className="flex flex-wrap justify-end gap-2 px-5 py-3 border-t border-line-soft">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={busy} disabled={submitDisabled} variant={danger ? "danger-solid" : "primary"}>
            {submitLabel}
          </Button>
        </footer>
      </form>
    </Dialog>
  );
}

/* ---------------------------------------------- toasts, prompt, confirm */

const ToastContext = createContext(null);
const AskContext = createContext(null);

export function UiProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const [ask, setAsk] = useState(null);
  const [text, setText] = useState("");

  const push = useCallback((tone, message) => {
    const id = Math.random().toString(36).slice(2);
    setToasts((list) => [...list.slice(-3), { id, tone, message }]);
    setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), tone === "error" ? 7000 : 4200);
  }, []);
  const toast = useMemo(() => ({ success: (m) => push("success", m), error: (m) => push("error", m), info: (m) => push("info", m) }), [push]);

  const askFor = useCallback(
    (options) =>
      new Promise((resolve) => {
        setText(options.initial ?? "");
        setAsk({ ...options, resolve });
      }),
    [],
  );
  const close = (value) => {
    ask?.resolve(value);
    setAsk(null);
  };

  return (
    <ToastContext.Provider value={toast}>
      <AskContext.Provider value={askFor}>
        {children}
        <FormDialog
          open={Boolean(ask)}
          onClose={() => close(ask?.kind === "confirm" ? false : null)}
          title={ask?.title}
          description={ask?.description}
          submitLabel={ask?.confirmLabel ?? "Confirm"}
          danger={ask?.danger}
          onSubmit={() => close(ask?.kind === "confirm" ? true : text.trim())}
        >
          {ask?.message && <p>{ask.message}</p>}
          {ask?.kind === "prompt" && (
            <Field label={ask.label ?? "Reason"} hint={ask.hint}>
              {ask.multiline === false ? (
                <Input value={text} onChange={(e) => setText(e.target.value)} required={ask.required !== false} autoFocus placeholder={ask.placeholder} />
              ) : (
                <Textarea value={text} onChange={(e) => setText(e.target.value)} required={ask.required !== false} autoFocus placeholder={ask.placeholder} />
              )}
            </Field>
          )}
        </FormDialog>
        <div aria-live="polite" className="fixed z-[60] bottom-4 right-4 left-4 sm:left-auto flex flex-col gap-2 items-end pointer-events-none">
          {toasts.map((t) => (
            <div
              key={t.id}
              className={cx(
                "toast-in pointer-events-auto max-w-sm w-full sm:w-auto flex items-start gap-2.5 rounded-[var(--radius-control)] px-4 py-3 text-sm shadow-lg border",
                t.tone === "error" ? "bg-paper border-red/40 text-ink" : "bg-ink text-paper border-ink",
              )}
              role={t.tone === "error" ? "alert" : "status"}
            >
              {t.tone === "error" ? <AlertTriangle className="size-4 mt-0.5 text-red shrink-0" aria-hidden /> : <CheckCircle2 className="size-4 mt-0.5 text-brass-bright shrink-0" aria-hidden />}
              <span>{t.message}</span>
            </div>
          ))}
        </div>
      </AskContext.Provider>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext) ?? { success: () => {}, error: () => {}, info: () => {} };
}

/** Asks for a short text such as a reason: const reason = await prompt({ title }) */
export function usePrompt() {
  const ask = useContext(AskContext);
  return useCallback((options) => ask({ kind: "prompt", ...options }), [ask]);
}

/** Asks yes/no: if (await confirm({ title, message })) ... */
export function useConfirm() {
  const ask = useContext(AskContext);
  return useCallback((options) => ask({ kind: "confirm", ...options }), [ask]);
}

/* -------------------------------------------------------------- menus */

export function Menu({ button, children, align = "right", label }) {
  const [open, setOpen] = useState(false);
  const root = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => {
      if (root.current && !root.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === "Escape") {
        setOpen(false);
        root.current?.querySelector("button")?.focus();
      }
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);
  return (
    <div className="relative" ref={root} onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}>
      <button type="button" aria-expanded={open} aria-label={label} onClick={() => setOpen((v) => !v)} className="flex items-center rounded-full">
        {button}
      </button>
      {open && (
        <div className={cx("absolute z-50 mt-2 min-w-56 bg-paper border border-line rounded-[var(--radius-panel)] shadow-xl", align === "right" ? "right-0" : "left-0")}>
          {typeof children === "function" ? children(() => setOpen(false)) : children}
        </div>
      )}
    </div>
  );
}
