// #10 Room asset and inventory tracking.
import { useState } from "react";
import { Minus, PackagePlus, Pencil, Plus, Trash2 } from "lucide-react";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { money, relative } from "../../lib/format";
import { Async, Button, Empty, Field, FormDialog, Input, Ledger, Money, PageHeader, Panel, Select, Table, Textarea, Toolbar, useConfirm, useForm } from "../../components/ui";
import { ASSET_CATEGORIES, CONDITIONS } from "./shared";

function roomsOf(tree) {
  return (tree?.buildings ?? []).flatMap((b) => (b.floors ?? []).flatMap((f) => (f.rooms ?? []).map((r) => ({ id: r.id, label: `${b.name}-${r.room_number}`, name: `Building ${b.name}, room ${r.room_number}` }))));
}

const BLANK = { name: "", category: "furniture", quantity: 1, condition: "good", unit_cost: "", notes: "", room_id: "" };

function AssetDialog({ open, onClose, asset, rooms, defaultRoom, onSaved }) {
  const [form, set, setForm] = useForm(BLANK);
  const [wasOpen, setWasOpen] = useState(false);
  const [run, busy] = useAction();
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) setForm(asset ? { ...BLANK, ...asset, notes: asset.notes ?? "", unit_cost: asset.unit_cost } : { ...BLANK, room_id: defaultRoom || "" });
  }
  async function submit() {
    const common = { name: form.name, category: form.category, condition: form.condition, unit_cost: Number(form.unit_cost || 0), notes: form.notes || null };
    const out = asset
      ? await run(() => api.patch(`/api/assets/${asset.id}`, common), { success: "Item saved" })
      : await run(() => api.post(`/api/rooms/${form.room_id}/assets`, { ...common, quantity: Number(form.quantity) }), { success: (a) => `${a.name} added to ${a.room_label}` });
    if (out.ok) {
      onSaved();
      onClose();
    }
  }
  return (
    <FormDialog open={open} onClose={onClose} title={asset ? `Edit ${asset.name}` : "Add an item"} onSubmit={submit} submitLabel={asset ? "Save item" : "Add item"} busy={Boolean(busy)}>
      <div className="grid sm:grid-cols-2 gap-4">
        {!asset && (
          <Field label="Room" className="sm:col-span-2">
            <Select value={form.room_id} onChange={set("room_id")} required placeholder="Choose a room" options={rooms.map((r) => [r.id, r.name])} />
          </Field>
        )}
        <Field label="Item">
          <Input value={form.name} onChange={set("name")} required placeholder="e.g. Bed frame, ceiling fan" />
        </Field>
        <Field label="Category">
          <Select value={form.category} onChange={set("category")} options={ASSET_CATEGORIES} />
        </Field>
        {!asset && (
          <Field label="Quantity">
            <Input type="number" min={1} max={500} value={form.quantity} onChange={set("quantity")} required />
          </Field>
        )}
        <Field label="Condition">
          <Select value={form.condition} onChange={set("condition")} options={CONDITIONS} />
        </Field>
        <Field label="Replacement cost each (৳)">
          <Input type="number" min={0} step={50} value={form.unit_cost} onChange={set("unit_cost")} />
        </Field>
        <Field label="Notes" optional className="sm:col-span-2">
          <Textarea value={form.notes} onChange={set("notes")} rows={2} />
        </Field>
      </div>
    </FormDialog>
  );
}

export default function AssetsPage() {
  const properties = useApi("/api/properties");
  const [filters, set, setFilters] = useForm({ property_id: "", room_id: "", condition: "" });
  const propertyId = filters.property_id || properties.data?.[0]?.id || "";
  const tree = useApi(propertyId ? `/api/properties/${propertyId}` : null);
  const rooms = roomsOf(tree.data);
  const query = { property_id: propertyId || undefined, room_id: filters.room_id || undefined, condition: filters.condition || undefined };
  const assets = useApi(propertyId ? "/api/assets" : null, query);
  const summary = useApi(propertyId ? "/api/assets/summary" : null, { property_id: propertyId });
  const [dialog, setDialog] = useState(null);
  const [run, busy] = useAction();
  const confirm = useConfirm();
  const reload = () => {
    assets.refresh();
    summary.refresh();
  };

  async function adjust(a, delta) {
    const out = await run(() => api.post(`/api/assets/${a.id}/adjust`, { delta }), { key: a.id + delta });
    if (out.ok) reload();
  }
  async function setCondition(a, condition) {
    const out = await run(() => api.patch(`/api/assets/${a.id}`, { condition }), { key: `${a.id}c`, success: `${a.name} marked ${condition}` });
    if (out.ok) reload();
  }
  async function remove(a) {
    if (!(await confirm({ title: `Remove ${a.name} from ${a.room_label}?`, confirmLabel: "Remove item", danger: true }))) return;
    const out = await run(() => api.del(`/api/assets/${a.id}`), { key: `${a.id}d`, success: "Item removed" });
    if (out.ok) reload();
  }

  const by = summary.data?.by_condition ?? {};
  return (
    <>
      <PageHeader
        title="Room inventory"
        description="Furniture and fittings in each room. Check-in and move-out inspections start from this list, and damage is charged at the replacement cost."
        actions={
          <Button icon={PackagePlus} onClick={() => setDialog({})} disabled={!rooms.length}>
            Add item
          </Button>
        }
      />
      <Toolbar>
        <Field label="Property" className="w-64">
          <Select value={propertyId} onChange={(e) => setFilters({ property_id: e.target.value, room_id: "", condition: filters.condition })} options={(properties.data ?? []).map((p) => [p.id, p.name])} />
        </Field>
        <Field label="Room" className="w-56">
          <Select value={filters.room_id} onChange={set("room_id")} placeholder="All rooms" options={rooms.map((r) => [r.id, r.name])} />
        </Field>
        <Field label="Condition" className="w-44">
          <Select value={filters.condition} onChange={set("condition")} placeholder="Any condition" options={CONDITIONS} />
        </Field>
      </Toolbar>
      {summary.data && (
        <Ledger
          className="mb-5"
          items={[
            { label: "Items", value: summary.data.total_items },
            { label: "Good", value: by.good ?? 0, tone: "green" },
            { label: "Fair", value: by.fair ?? 0 },
            { label: "Damaged", value: by.damaged ?? 0, tone: by.damaged ? "red" : undefined },
            { label: "Missing", value: by.missing ?? 0, tone: by.missing ? "red" : undefined },
            { label: "Cost to replace", value: money(summary.data.estimated_loss), tone: summary.data.estimated_loss ? "red" : undefined },
          ]}
        />
      )}
      <Panel padded={false}>
        <div className="px-5 py-3">
          <Async state={assets}>
            {(rows) => (
              <Table
                rows={rows}
                empty={<Empty title="No items listed" action={rooms.length > 0 && <Button icon={PackagePlus} onClick={() => setDialog({})}>Add item</Button>}>Add each room's furniture so inspections have a checklist.</Empty>}
                columns={[
                  { key: "name", label: "Item", render: (a) => <><div className="font-medium">{a.name}</div><div className="text-xs text-ink-soft">{ASSET_CATEGORIES.find(([k]) => k === a.category)?.[1]}{a.notes ? `, ${a.notes}` : ""}</div></> },
                  { key: "room", label: "Room", render: (a) => a.room_label },
                  {
                    key: "qty",
                    label: "Quantity",
                    render: (a) => (
                      <div className="inline-flex items-center gap-1">
                        <Button size="sm" variant="ghost" icon={Minus} aria-label={`One fewer ${a.name}`} disabled={a.quantity <= 0} busy={busy === a.id + -1} onClick={() => adjust(a, -1)} />
                        <span className="num text-lg w-8 text-center">{a.quantity}</span>
                        <Button size="sm" variant="ghost" icon={Plus} aria-label={`One more ${a.name}`} busy={busy === a.id + 1} onClick={() => adjust(a, 1)} />
                      </div>
                    ),
                  },
                  {
                    key: "condition",
                    label: "Condition",
                    render: (a) => <Select aria-label={`Condition of ${a.name}`} className="!py-1 !w-32" value={a.condition} onChange={(e) => setCondition(a, e.target.value)} options={CONDITIONS} />,
                  },
                  { key: "value", label: "Replacement", align: "right", render: (a) => <><Money value={a.replacement_value} /><div className="text-xs text-ink-soft">updated {relative(a.updated_at)}</div></> },
                  {
                    key: "act",
                    label: "",
                    align: "right",
                    render: (a) => (
                      <div className="flex justify-end">
                        <Button size="sm" variant="ghost" icon={Pencil} aria-label={`Edit ${a.name}`} onClick={() => setDialog({ asset: a })} />
                        <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Remove ${a.name}`} busy={busy === `${a.id}d`} onClick={() => remove(a)} />
                      </div>
                    ),
                  },
                ]}
              />
            )}
          </Async>
        </div>
      </Panel>
      <AssetDialog open={Boolean(dialog)} asset={dialog?.asset} rooms={rooms} defaultRoom={filters.room_id} onClose={() => setDialog(null)} onSaved={reload} />
    </>
  );
}
