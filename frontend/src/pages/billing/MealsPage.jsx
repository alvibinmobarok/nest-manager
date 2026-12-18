// #14 Meal plans: tenants subscribe and skip meals ahead of time for a credit;
// managers set plans and see how many meals to cook.
import { useState } from "react";
import { CalendarX, Coffee, Moon, Plus, Sun, UtensilsCrossed } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { addDays, date, monthLabel, monthStart, todayISO } from "../../lib/format";
import { Async, Button, Checkbox, Empty, Field, FormDialog, Input, Money, PageHeader, Panel, Select, Status, Table, Textarea, Toolbar, useConfirm, useForm } from "../../components/ui";


const MEALS = [
  ["breakfast", "Breakfast"],
  ["lunch", "Lunch"],
  ["dinner", "Dinner"],
];
const mealIcons = { breakfast: Coffee, lunch: Sun, dinner: Moon };
const mealName = (m) => MEALS.find(([k]) => k === m)?.[1] ?? m;

function PlanSummary({ plan }) {
  return (
    <p className="text-sm text-ink-soft">
      {plan.meals_included.map(mealName).join(", ")}. Skip up to {plan.max_skips_per_month} meals a month, at least {plan.skip_cutoff_hours} hours ahead, for <Money value={plan.skip_credit_per_meal} /> off each.
    </p>
  );
}

function TenantMeals() {
  const sub = useApi("/api/meals/subscription");
  const plans = useApi("/api/meals/plans");
  const [skip, setSkip] = useState({ meal_date: addDays(todayISO(), 1), meal_type: "lunch" });
  const current = sub.data;
  const meals = current?.plan.meals_included ?? [];
  const selectedMeal = meals.includes(skip.meal_type) ? skip.meal_type : meals[0];
  const firstDay = current?.start_date > todayISO() ? current.start_date : todayISO();
  const lastDay = current?.end_date ? addDays(current.end_date, -1) : null;
  const skipDay = skip.meal_date && skip.meal_date < firstDay ? firstDay
    : lastDay && skip.meal_date > lastDay ? lastDay : skip.meal_date;
  const month = monthStart(skipDay || firstDay);
  const skips = useApi("/api/meals/skips", { month });
  const charges = useApi("/api/meals/charges", { month });
  const refresh = () => {
    sub.refresh();
    skips.refresh();
    charges.refresh();
  };
  const [start, setStart] = useState(todayISO());
  const [run, busy] = useAction();
  const confirm = useConfirm();

  async function subscribe(plan) {
    const out = await run(() => api.post("/api/meals/subscribe", { plan_id: plan.id, start_date: start }), { key: plan.id, success: `Subscribed to ${plan.name}. It's added to your monthly bill.` });
    if (out.ok) refresh();
  }
  async function addSkip(s, event) {
    event.preventDefault();
    const out = await run(() => api.post("/api/meals/skips", { subscription_id: s.id, meal_date: skipDay, meal_type: selectedMeal }), { key: "skip", success: `${mealName(selectedMeal)} on ${date(skipDay)} skipped` });
    if (out.ok) refresh();
  }
  async function undo(k) {
    const out = await run(() => api.del(`/api/meals/skips/${k.id}`), { key: k.id, success: "Skip removed" });
    if (out.ok) refresh();
  }
  async function cancel(s) {
    if (!(await confirm({ title: `Stop ${s.plan.name}?`, message: "Meals stop today. This month's bill counts only the days you were subscribed.", confirmLabel: "Stop meal plan", danger: true }))) return;
    const out = await run(() => api.post(`/api/meals/subscriptions/${s.id}/cancel`, { end_date: todayISO() }), { key: "cancel", success: "Meal plan stopped" });
    if (out.ok) refresh();
  }

  return (
    <>
      <PageHeader title="Meal plans" description="Choose your meals and see how skips and extra meals affect your monthly bill." />
      <Async state={sub}>
        {(s) =>
          s ? (
            <div className="grid gap-5 lg:grid-cols-2">
              <Panel title={s.plan.name} actions={<Status value={s.status} />}>
                <p className="num text-[2.4rem] leading-none font-semibold">
                  <Money value={s.plan.monthly_fee} />
                </p>
                <p className="text-sm text-ink-soft mb-3">per month · {s.status === "scheduled" ? "Starts" : "Started"} {date(s.start_date)}</p>
                <PlanSummary plan={s.plan} />
                <p className="mt-3">
                  {s.skips_this_month ?? 0} of {s.plan.max_skips_per_month} skips used this month.
                </p>
                {s.status !== "cancelled" && (
                  <Button variant="ghost" className="mt-3 -ml-3" busy={busy === "cancel"} onClick={() => cancel(s)}>
                    Stop meal plan
                  </Button>
                )}
              </Panel>
              <Panel title="Skip a meal" description="Breakfast at 8 am, lunch at 1 pm and dinner at 8.30 pm (Dhaka time).">
                {s.status !== "cancelled" && (
                  <form onSubmit={(e) => addSkip(s, e)} className="grid sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] lg:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-3 items-end mb-5">
                    <Field label="Day">
                      <Input type="date" value={skipDay} min={firstDay} max={lastDay ?? undefined} onChange={(e) => setSkip((k) => ({ ...k, meal_date: e.target.value }))} required />
                    </Field>
                    <Field label="Meal">
                      <Select value={selectedMeal ?? ""} onChange={(e) => setSkip((k) => ({ ...k, meal_type: e.target.value }))} options={MEALS.filter(([k]) => s.plan.meals_included.includes(k))} />
                    </Field>
                    <Button type="submit" icon={CalendarX} disabled={Boolean(busy) || !s.plan.max_skips_per_month} busy={busy === "skip"}>
                      Skip
                    </Button>
                  </form>
                )}
                <h3 className="font-medium mb-1">Skipped in {monthLabel(month, true)}</h3>
                <Async state={skips.loading ? { ...skips, data: undefined } : skips}>
                  {(rows) =>
                    rows.length ? (
                      <ul className="divide-y divide-line-soft">
                        {rows.map((k) => (
                          <li key={k.id} className="flex items-center justify-between py-2">
                            <span>
                              {mealName(k.meal_type)}, {date(k.meal_date, { weekday: "short", year: undefined })}
                            </span>
                            {k.can_undo && (
                              <Button size="sm" variant="ghost" busy={busy === k.id} onClick={() => undo(k)}>
                                Undo
                              </Button>
                            )}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-ink-soft text-sm">No skips for this month.</p>
                    )
                  }
                </Async>
              </Panel>
              <Panel className="lg:col-span-2" title="Estimated meal charges" description={monthLabel(month, true)}>
                <Async state={charges.loading ? { ...charges, data: undefined } : charges}>
                  {(lines) => (
                    <dl className="divide-y divide-line-soft">
                      {lines.map((line, index) => (
                        <div className="flex items-center justify-between gap-4 py-2" key={index}>
                          <dt>{line.description}</dt>
                          <dd><Money value={line.amount} /></dd>
                        </div>
                      ))}
                      <div className="flex items-center justify-between pt-3 font-semibold text-green-deep">
                        <dt>Estimated total</dt>
                        <dd className="num text-2xl"><Money value={lines.reduce((sum, line) => sum + line.amount, 0)} /></dd>
                      </div>
                    </dl>
                  )}
                </Async>
              </Panel>
            </div>
          ) : (
            <>
              <Field label="Start from" className="w-48 mb-4">
                <Input type="date" value={start} min={todayISO()} onChange={(e) => setStart(e.target.value)} />
              </Field>
              <Async state={plans}>
                {(list) =>
                  list.filter((p) => p.is_active).length ? (
                    <ul className="grid gap-4 md:grid-cols-2">
                      {list.filter((p) => p.is_active).map((p) => (
                        <li key={p.id}>
                          <Panel title={p.name}>
                            <p className="num text-[2.2rem] leading-none font-semibold"><Money value={p.monthly_fee} /></p>
                            <p className="text-sm text-ink-soft mb-2">a month</p>
                            {p.description && <p className="mb-2">{p.description}</p>}
                            <PlanSummary plan={p} />
                            <Button className="mt-4" icon={UtensilsCrossed} disabled={!start || start < todayISO() || Boolean(busy)} busy={busy === p.id} onClick={() => subscribe(p)}>
                              Subscribe
                            </Button>
                          </Panel>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <Panel>
                      <Empty icon={UtensilsCrossed} title="No meal plans at your property">Ask the manager whether the kitchen offers a plan.</Empty>
                    </Panel>
                  )
                }
              </Async>
            </>
          )
        }
      </Async>
    </>
  );
}

const PLAN_BLANK = { name: "", description: "", meals_included: ["breakfast", "lunch", "dinner"], monthly_fee: "", skip_credit_per_meal: 60, skip_cutoff_hours: 12, max_skips_per_month: 10, is_active: true };

function PlanDialog({ open, onClose, plan, propertyId, onSaved }) {
  const [form, setForm] = useState(() => plan ? { ...PLAN_BLANK, ...plan, description: plan.description ?? "" } : PLAN_BLANK);
  const [run, busy] = useAction();
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
  const toggleMeal = (m) => setForm((f) => ({ ...f, meals_included: f.meals_included.includes(m) ? f.meals_included.filter((x) => x !== m) : [...f.meals_included, m] }));

  async function submit() {
    const body = {
      name: form.name.trim(),
      description: form.description || null,
      meals_included: MEALS.map(([k]) => k).filter((k) => form.meals_included.includes(k)),
      monthly_fee: Number(form.monthly_fee),
      skip_credit_per_meal: Number(form.skip_credit_per_meal),
      skip_cutoff_hours: Number(form.skip_cutoff_hours),
      max_skips_per_month: Number(form.max_skips_per_month),
    };
    const out = plan
      ? await run(() => api.patch(`/api/meals/plans/${plan.id}`, { ...body, is_active: form.is_active }), { success: "Plan saved" })
      : await run(() => api.post("/api/meals/plans", { ...body, property_id: propertyId }), { success: "Plan added" });
    if (out.ok) {
      onSaved();
      onClose();
    }
  }

  return (
    <FormDialog open={open} onClose={onClose} title={plan ? `Edit ${plan.name}` : "Add a meal plan"} onSubmit={submit} submitLabel={plan ? "Save plan" : "Add plan"} busy={Boolean(busy)} submitDisabled={!form.meals_included.length || form.name.trim().length < 2}>
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label="Name">
          <Input minLength={2} maxLength={80} value={form.name} onChange={set("name")} required placeholder="e.g. Full board" />
        </Field>
        <Field label="Monthly fee (৳)" hint={plan ? "New prices apply to new subscriptions." : undefined}>
          <Input type="number" min="0.01" step="0.01" value={form.monthly_fee} onChange={set("monthly_fee")} required />
        </Field>
        <fieldset className="sm:col-span-2">
          <legend className="text-sm font-medium mb-1">Meals</legend>
          <div className="flex gap-5">
            {MEALS.map(([k, label]) => (
              <Checkbox key={k} label={label} checked={form.meals_included.includes(k)} onChange={() => toggleMeal(k)} />
            ))}
          </div>
        </fieldset>
        <Field label="Credit per skipped meal (৳)">
          <Input type="number" min={0} step="0.01" value={form.skip_credit_per_meal} onChange={set("skip_credit_per_meal")} />
        </Field>
        <Field label="Skip at least (hours ahead)">
          <Input type="number" min={0} max={72} value={form.skip_cutoff_hours} onChange={set("skip_cutoff_hours")} />
        </Field>
        <Field label="Skips allowed a month">
          <Input type="number" min={0} max={93} value={form.max_skips_per_month} onChange={set("max_skips_per_month")} />
        </Field>
        {plan && (
          <div className="flex items-end pb-2">
            <Checkbox label="Open for new subscribers" checked={form.is_active} onChange={set("is_active")} />
          </div>
        )}
        <Field label="Description" optional className="sm:col-span-2">
          <Textarea maxLength={500} value={form.description} onChange={set("description")} rows={2} />
        </Field>
      </div>
    </FormDialog>
  );
}

function ExtraMealDialog({ subscription, onClose }) {
  const [run, busy] = useAction();
  const [form, set] = useForm({ meal_date: todayISO(), description: "", amount: "" });

  async function submit() {
    const result = await run(
      () => api.post("/api/meals/extras", { ...form, subscription_id: subscription.id }),
      { success: "Extra meal added to the monthly charges" },
    );
    if (result.ok) onClose();
  }

  return (
    <FormDialog open onClose={onClose} title="Record an extra meal" description={subscription.tenant_name}
      onSubmit={submit} busy={Boolean(busy)} submitLabel="Add charge" submitDisabled={form.description.trim().length < 2}>
      <Field label="Meal">
        <Input value={form.description} onChange={set("description")} maxLength={100} required placeholder="e.g. Guest lunch" />
      </Field>
      <div className="grid sm:grid-cols-2 gap-3">
        <Field label="Served on">
          <Input type="date" min={subscription.start_date} max={todayISO()} value={form.meal_date} onChange={set("meal_date")} required />
        </Field>
        <Field label="Amount (৳)">
          <Input type="number" min="0.01" step="0.01" value={form.amount} onChange={set("amount")} required />
        </Field>
      </div>
    </FormDialog>
  );
}

function ManagerMeals() {
  const properties = useApi("/api/properties");
  const [propertyId, setPropertyId] = useState("");
  const [day, setDay] = useState(todayISO());
  const pid = propertyId || properties.data?.[0]?.id || "";
  return (
    <Async state={properties}>
      {(rows) => pid ? (
        <PropertyMeals key={pid} pid={pid} properties={rows} setPropertyId={setPropertyId} day={day} setDay={setDay} />
      ) : <Empty icon={UtensilsCrossed} title="No properties assigned">A property is needed to offer meal plans.</Empty>}
    </Async>
  );
}

function PropertyMeals({ pid, properties, setPropertyId, day, setDay }) {
  const [extra, setExtra] = useState(null);
  const plans = useApi(pid ? "/api/meals/plans" : null, { property_id: pid });
  const subs = useApi(pid ? "/api/meals/subscriptions" : null, { property_id: pid });
  const counts = useApi(pid ? "/api/meals/counts" : null, { property_id: pid, day });
  const [dialog, setDialog] = useState(null);

  return (
    <>
      <PageHeader title="Meal plans" description="Plan kitchen portions, manage subscriptions and record extra meals." actions={<Button icon={Plus} disabled={!pid} onClick={() => setDialog({})}>Add plan</Button>} />
      <Toolbar>
        <Field label="Property" className="w-60">
          <Select value={pid} onChange={(e) => setPropertyId(e.target.value)} options={properties.map((p) => [p.id, p.name])} />
        </Field>
        <Field label="Kitchen date" className="w-48">
          <Input type="date" value={day} onChange={(e) => setDay(e.target.value || todayISO())} />
        </Field>
      </Toolbar>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)]">
        <Panel title={`Kitchen count for ${date(day, { weekday: "short", year: undefined })}`}>
          <Async state={counts.loading ? { ...counts, data: undefined } : counts}>
            {(rows) =>
              rows.length ? (
                <ul className="grid grid-cols-3 divide-x divide-line-soft">
                  {rows.map((c) => {
                    const Icon = mealIcons[c.meal_type];
                    return (
                    <li key={c.meal_type} className="text-center px-2">
                      <Icon aria-hidden className="size-5 mx-auto mb-2 text-green" />
                      <div className="text-sm text-ink-soft">{mealName(c.meal_type)}</div>
                      <div className="num text-[2.6rem] leading-none font-semibold my-1">{c.to_prepare}</div>
                      <div className="text-xs text-ink-soft">
                        {c.skipped} skipped
                      </div>
                    </li>
                    );
                  })}
                </ul>
              ) : (
                <p className="text-ink-soft">No one is on a meal plan here.</p>
              )
            }
          </Async>
        </Panel>
        <Panel title="Plans" padded={false}>
          <div className="px-5 py-3">
            <Async state={plans}>
              {(rows) => (
                <Table
                  rows={rows}
                  empty={<Empty icon={UtensilsCrossed} title="No meal plans yet" />}
                  columns={[
                    { key: "name", label: "Plan", render: (p) => <><div className="font-medium">{p.name}</div><div className="text-xs text-ink-soft">{p.meals_included.map(mealName).join(", ")}</div></> },
                    { key: "fee", label: "Monthly", align: "right", render: (p) => <Money value={p.monthly_fee} /> },
                    { key: "credit", label: "Skip credit", align: "right", render: (p) => <Money value={p.skip_credit_per_meal} /> },
                    { key: "status", label: "Status", render: (p) => <Status value={p.is_active ? "active" : "inactive"}>{p.is_active ? "Open" : "Closed"}</Status> },
                    { key: "act", label: "", align: "right", render: (p) => <Button size="sm" variant="ghost" onClick={() => setDialog({ plan: p })}>Edit</Button> },
                  ]}
                />
              )}
            </Async>
          </div>
        </Panel>
        <Panel title="Subscribers" padded={false} className="xl:col-span-2">
          <div className="px-5 py-3">
            <Async state={subs}>
              {(rows) => (
                <Table
                  rows={rows}
                  empty={<p className="text-ink-soft py-2">No subscribers.</p>}
                  columns={[
                    { key: "tenant", label: "Tenant", render: (s) => s.tenant_name },
                    { key: "plan", label: "Plan", render: (s) => s.plan.name },
                    { key: "since", label: "Since", render: (s) => date(s.start_date) },
                    { key: "skips", label: "Skips this month", align: "right", render: (s) => s.skips_this_month ?? 0 },
                    { key: "status", label: "Status", render: (s) => <Status value={s.status} /> },
                    { key: "extra", label: "", align: "right", render: (s) => s.status === "active" && (
                      <Button icon={Plus} variant="secondary" size="sm" onClick={() => setExtra(s)}>Extra meal</Button>
                    ) },
                  ]}
                />
              )}
            </Async>
          </div>
        </Panel>
      </div>
      {dialog && <PlanDialog
        open
        plan={dialog?.plan}
        propertyId={pid}
        onClose={() => setDialog(null)}
        onSaved={() => {
          subs.refresh();
          plans.refresh();
          counts.refresh();
        }}
      />}
      {extra && <ExtraMealDialog subscription={extra} onClose={() => setExtra(null)} />}
    </>
  );
}

export default function MealsPage() {
  const { user } = useAuth();
  return user.role === "tenant" ? <TenantMeals /> : <ManagerMeals />;
}
