// #4 Property and room management, laid out as the front-desk key board:
// buildings, floors, room plates and one key tag per bed.
import { useState } from "react";
import { useParams } from "react-router-dom";
import { BedDouble, Building2, ImageMinus, Layers, Pencil, Plus, Trash2, UserCog } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { useLive } from "../../lib/realtime";
import { hasRoute } from "../../lib/registry";
import { date, percent } from "../../lib/format";
import { BED_STATES, KeyLegend, RoomPlate } from "../../components/KeyTag";
import FilePicker from "../../components/FilePicker";
import { Async, Button, ButtonLink, Checkbox, Dialog, Facts, Field, FormDialog, Input, Ledger, Menu, Note, PageHeader, Panel, Select, Status, Textarea, useConfirm, useForm, usePrompt } from "../../components/ui";
import { AMENITY_LABELS, ROOM_TYPES } from "./shared";
import { PropertyForm } from "./PropertyForm";

const ROOM_BLANK = { room_number: "", room_type: "double", capacity: 2, monthly_rent: "", amenities: [], description: "", status: "active" };

function RoomDialog({ open, onClose, room, floor, onSaved }) {
  const editing = Boolean(room);
  const [form, set, setForm] = useForm(ROOM_BLANK);
  const [photos, setPhotos] = useState([]);
  const [run, busy] = useAction();
  const [lastOpen, setLastOpen] = useState(false);
  if (open !== lastOpen) {
    setLastOpen(open);
    if (open) {
      setForm(room ? { ...ROOM_BLANK, ...room, description: room.description ?? "" } : ROOM_BLANK);
      setPhotos([]);
    }
  }
  const toggle = (key) => setForm((f) => ({ ...f, amenities: f.amenities.includes(key) ? f.amenities.filter((a) => a !== key) : [...f.amenities, key] }));

  async function submit() {
    const body = { room_number: form.room_number, room_type: form.room_type, monthly_rent: Number(form.monthly_rent), amenities: form.amenities, description: form.description || null };
    const out = editing
      ? await run(() => api.patch(`/api/rooms/${room.id}`, { ...body, status: form.status }), { success: "Room saved" })
      : await run(() => api.post(`/api/floors/${floor.id}/rooms`, { ...body, capacity: Number(form.capacity) }), { success: (r) => `Room ${r.room_number} added with ${r.beds.length} beds` });
    if (out.ok) {
      onSaved();
      onClose();
    }
  }

  async function addPhotos(refs) {
    for (const ref of refs) {
      const out = await run(() => api.post(`/api/rooms/${room.id}/photos`, { path: ref.path }), { key: "photo", success: "Photo added" });
      if (!out.ok) break;
    }
    setPhotos([]);
    onSaved();
  }

  async function removePhoto(path) {
    const out = await run(() => api.del(`/api/rooms/${room.id}/photos`, { path }), { key: "photo", success: "Photo removed" });
    if (out.ok) onSaved();
  }

  return (
    <FormDialog open={open} onClose={onClose} wide title={editing ? `Room ${room.room_number}` : `New room on floor ${floor?.floor_number}`} onSubmit={submit} submitLabel={editing ? "Save room" : "Add room"} busy={busy === true}>
      <div className="grid sm:grid-cols-4 gap-4">
        <Field label="Room number">
          <Input value={form.room_number} onChange={set("room_number")} required maxLength={20} />
        </Field>
        <Field label="Type">
          <Select value={form.room_type} onChange={set("room_type")} options={ROOM_TYPES} />
        </Field>
        {editing ? (
          <Field label="Status">
            <Select value={form.status} onChange={set("status")} options={[["active", "Open for booking"], ["maintenance", "Under repair"], ["inactive", "Closed"]]} />
          </Field>
        ) : (
          <Field label="Beds" hint="Named A, B, C…">
            <Input type="number" min={1} max={20} value={form.capacity} onChange={set("capacity")} required />
          </Field>
        )}
        <Field label="Rent per bed (৳ a month)">
          <Input type="number" min={0} step={100} value={form.monthly_rent} onChange={set("monthly_rent")} required />
        </Field>
      </div>
      <fieldset>
        <legend className="text-sm font-medium mb-1.5">Amenities</legend>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-x-4 gap-y-1.5">
          {Object.entries(AMENITY_LABELS).map(([key, label]) => (
            <Checkbox key={key} label={label} checked={form.amenities.includes(key)} onChange={() => toggle(key)} />
          ))}
        </div>
      </fieldset>
      <Field label="Description" optional>
        <Textarea value={form.description} onChange={set("description")} />
      </Field>
      {editing && (
        <div>
          <p className="text-sm font-medium mb-1.5">Photos</p>
          {room.photo_urls?.length > 0 && (
            <ul className="flex flex-wrap gap-2 mb-2">
              {room.photo_urls.map((url, i) => (
                <li key={url} className="relative">
                  <img src={url} alt={`Photo ${i + 1}`} className="w-28 h-20 object-cover rounded-md border border-line" />
                  <button type="button" onClick={() => removePhoto(room.photo_paths[i])} className="absolute top-1 right-1 bg-paper/90 rounded-md p-1 hover:bg-red-soft" aria-label={`Remove photo ${i + 1}`}>
                    <ImageMinus className="size-4 text-red" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <FilePicker bucket="room-photos" images multiple max={8} value={photos} onChange={addPhotos} label="Add photos" />
        </div>
      )}
    </FormDialog>
  );
}

function BedDialog({ bed, room, onClose, onSaved }) {
  const [run, busy] = useAction();
  const confirm = useConfirm();
  if (!bed) return <Dialog open={false} onClose={onClose} title="" />;
  const repair = bed.status === "maintenance";

  async function setStatus(status) {
    const out = await run(() => api.patch(`/api/beds/${bed.id}`, { status }), { key: status, success: status === "maintenance" ? "Bed marked under repair" : "Bed is free to book again" });
    if (out.ok) onSaved();
  }
  async function remove() {
    if (!(await confirm({ title: `Remove bed ${bed.bed_number}?`, message: "Beds with a current or future stay can't be removed.", confirmLabel: "Remove bed", danger: true }))) return;
    const out = await run(() => api.del(`/api/beds/${bed.id}`), { key: "delete", success: "Bed removed" });
    if (out.ok) onSaved();
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title={`Room ${room.room_number}, bed ${bed.bed_number}`}
      footer={
        <>
          <Button variant="danger" icon={Trash2} busy={busy === "delete"} onClick={remove}>
            Remove bed
          </Button>
          {repair ? (
            <Button busy={busy === "available"} onClick={() => setStatus("available")}>
              Mark repaired
            </Button>
          ) : (
            <Button variant="secondary" busy={busy === "maintenance"} onClick={() => setStatus("maintenance")}>
              Mark under repair
            </Button>
          )}
        </>
      }
    >
      <div className="p-5">
        <Facts
          items={[
            ["Now", BED_STATES[bed.occupancy] ?? bed.occupancy],
            ["Tenant", bed.occupant_name ?? "—"],
            [bed.occupancy === "reserved" ? "Reserved" : "Until", bed.occupied_until ? (bed.occupied_until.startsWith("from") ? bed.occupied_until : date(bed.occupied_until)) : "—"],
            ["Rent", `৳${room.monthly_rent.toLocaleString("en-IN")} a month`],
          ]}
          columns={2}
        />
        {repair && <Note className="mt-4">Beds under repair don't appear in search and can't be booked.</Note>}
      </div>
    </Dialog>
  );
}

function ManagerDialog({ open, onClose, property, onSaved }) {
  const managers = useApi(open ? "/api/users" : null, { role: "manager" });
  const [value, setValue] = useState(property.manager_id ?? "");
  const [wasOpen, setWasOpen] = useState(false);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) setValue(property.manager_id ?? "");
  }
  const [run, busy] = useAction();
  return (
    <FormDialog
      open={open}
      onClose={onClose}
      title="Property manager"
      description="The manager approves bookings, sets bills and handles requests for this property."
      submitLabel="Save manager"
      busy={Boolean(busy)}
      onSubmit={async () => {
        const out = await run(() => api.put(`/api/properties/${property.id}/manager`, { manager_id: value || null }), { success: "Manager updated" });
        if (out.ok) {
          onSaved();
          onClose();
        }
      }}
    >
      <Field label="Manager">
        <Select value={value} onChange={(e) => setValue(e.target.value)} placeholder="No manager (owner handles it)" options={(managers.data ?? []).map((m) => [m.id, m.full_name])} />
      </Field>
    </FormDialog>
  );
}

function Floor({ floor, onEditRoom, onAddRoom, onBed, onChanged }) {
  const [run] = useAction();
  const confirm = useConfirm();
  const prompt = usePrompt();

  async function addBed(room) {
    const label = await prompt({ title: `Add a bed to room ${room.room_number}`, label: "Bed name", hint: "Leave empty to use the next letter.", required: false, multiline: false, confirmLabel: "Add bed" });
    if (label === null) return;
    const out = await run(() => api.post(`/api/rooms/${room.id}/beds`, { bed_number: label || null }), { success: (b) => `Bed ${b.bed_number} added` });
    if (out.ok) onChanged();
  }
  async function removeRoom(room) {
    if (!(await confirm({ title: `Remove room ${room.room_number}?`, message: "Rooms with current or future stays can't be removed.", confirmLabel: "Remove room", danger: true }))) return;
    const out = await run(() => api.del(`/api/rooms/${room.id}`), { success: "Room removed" });
    if (out.ok) onChanged();
  }
  async function removeFloor() {
    if (!(await confirm({ title: `Remove floor ${floor.floor_number}?`, message: "Only empty floors can be removed.", confirmLabel: "Remove floor", danger: true }))) return;
    const out = await run(() => api.del(`/api/floors/${floor.id}`), { success: "Floor removed" });
    if (out.ok) onChanged();
  }

  return (
    <section className="mb-2">
      <div className="flex items-center justify-between gap-3 border-b border-line pb-1.5">
        <h3 className="font-display text-lg font-semibold">Floor {floor.floor_number}</h3>
        <div className="flex gap-1">
          <Button size="sm" variant="ghost" icon={Plus} onClick={() => onAddRoom(floor)}>
            Add room
          </Button>
          {!floor.rooms?.length && (
            <Button size="sm" variant="ghost" onClick={removeFloor}>
              Remove floor
            </Button>
          )}
        </div>
      </div>
      {(floor.rooms ?? [])
        .slice()
        .sort((a, b) => a.room_number.localeCompare(b.room_number, undefined, { numeric: true }))
        .map((room) => (
          <RoomPlate
            key={room.id}
            room={room}
            onBedClick={(bed) => onBed(bed, room)}
            actions={
              <>
                <span className="num text-lg font-semibold">৳{Number(room.monthly_rent).toLocaleString("en-IN")}</span>
                <Menu label={`Room ${room.room_number} actions`} button={<span className="text-sm text-ink-soft underline px-1">Manage</span>}>
                  {(close) => (
                    <div className="py-1 text-left">
                      {[
                        ["Edit room and photos", () => onEditRoom(room), Pencil],
                        ["Add a bed", () => addBed(room), BedDouble],
                        ["Remove room", () => removeRoom(room), Trash2],
                      ].map(([label, fn, Icon]) => (
                        <button
                          key={label}
                          type="button"
                          className="w-full flex items-center gap-2.5 px-4 py-2 hover:bg-wall text-left"
                          onClick={() => {
                            close();
                            fn();
                          }}
                        >
                          <Icon className="size-4" aria-hidden /> {label}
                        </button>
                      ))}
                    </div>
                  )}
                </Menu>
              </>
            }
          />
        ))}
      {!floor.rooms?.length && <p className="text-sm text-ink-soft py-4">No rooms on this floor yet.</p>}
    </section>
  );
}

function BuildingPanel({ building, onChanged, onEditRoom, onAddRoom, onBed }) {
  const [run, busy] = useAction();
  const confirm = useConfirm();
  const prompt = usePrompt();
  const floors = (building.floors ?? []).slice().sort((a, b) => a.floor_number - b.floor_number);

  async function addFloor() {
    const next = floors.length ? floors[floors.length - 1].floor_number + 1 : 1;
    const out = await run(() => api.post(`/api/buildings/${building.id}/floors`, { floor_number: next }), { success: `Floor ${next} added` });
    if (out.ok) onChanged();
  }
  async function rename() {
    const name = await prompt({ title: "Rename building", label: "Building name", initial: building.name, multiline: false, confirmLabel: "Rename" });
    if (!name) return;
    const out = await run(() => api.patch(`/api/buildings/${building.id}`, { name }), { success: "Building renamed" });
    if (out.ok) onChanged();
  }
  async function remove() {
    if (!(await confirm({ title: `Remove building ${building.name}?`, message: "Only buildings without rooms can be removed.", confirmLabel: "Remove building", danger: true }))) return;
    const out = await run(() => api.del(`/api/buildings/${building.id}`), { success: "Building removed" });
    if (out.ok) onChanged();
  }

  return (
    <Panel
      title={`Building ${building.name}`}
      actions={
        <>
          <Button size="sm" variant="secondary" icon={Layers} busy={Boolean(busy)} onClick={addFloor}>
            Add floor
          </Button>
          <Button size="sm" variant="ghost" onClick={rename}>
            Rename
          </Button>
          {!floors.some((f) => f.rooms?.length) && (
            <Button size="sm" variant="ghost" onClick={remove}>
              Remove
            </Button>
          )}
        </>
      }
    >
      {floors.length ? (
        floors.map((floor) => <Floor key={floor.id} floor={floor} onChanged={onChanged} onEditRoom={onEditRoom} onAddRoom={onAddRoom} onBed={onBed} />)
      ) : (
        <p className="text-sm text-ink-soft">Add a floor, then rooms on it.</p>
      )}
    </Panel>
  );
}

export default function PropertyBoardPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const tree = useApi(`/api/properties/${id}`);
  useLive({ topic: "availability", event: "changed" }, () => tree.refresh(), { pollMs: 20000 });
  const [editRoom, setEditRoom] = useState(null);
  const [addOn, setAddOn] = useState(null);
  const [bed, setBed] = useState(null);
  const [editing, setEditing] = useState(false);
  const [managerOpen, setManagerOpen] = useState(false);
  const [run, busy] = useAction();
  const prompt = usePrompt();

  async function addBuilding() {
    const name = await prompt({ title: "Add a building", label: "Building name", hint: "e.g. A, Main, North wing", multiline: false, confirmLabel: "Add building" });
    if (!name) return;
    const out = await run(() => api.post(`/api/properties/${id}/buildings`, { name }), { key: "building", success: `Building ${name} added` });
    if (out.ok) tree.refresh();
  }
  async function saveProperty(body) {
    const out = await run(() => api.patch(`/api/properties/${id}`, body), { key: "edit", success: "Property saved" });
    if (out.ok) {
      setEditing(false);
      tree.refresh();
    }
  }

  // Keep the open room / bed in sync with fresh data after each change.
  const rooms = (tree.data?.buildings ?? []).flatMap((b) => (b.floors ?? []).flatMap((f) => f.rooms ?? []));
  const currentRoom = editRoom && rooms.find((r) => r.id === editRoom.id);
  const bedRoom = bed && rooms.find((r) => r.id === bed.room.id);
  const currentBed = bedRoom?.beds.find((b) => b.id === bed.bed.id);

  return (
    <Async state={tree}>
      {(p) => (
        <>
          <PageHeader
            back={{ to: "/properties", label: "Properties" }}
            title={p.name}
            description={`${p.address}, ${[p.area, p.city].filter(Boolean).join(", ")}. Managed by ${p.manager?.full_name ?? "the owner"}.`}
            actions={
              <>
                {user.role === "owner" && (
                  <Button variant="secondary" icon={UserCog} onClick={() => setManagerOpen(true)}>
                    Manager
                  </Button>
                )}
                <Button variant="secondary" icon={Pencil} onClick={() => setEditing(true)}>
                  Edit details
                </Button>
                <Button icon={Building2} busy={busy === "building"} onClick={addBuilding}>
                  Add building
                </Button>
              </>
            }
          />
          <Ledger
            className="mb-5"
            items={[
              { label: "Beds", value: p.total_beds },
              { label: "Occupied", value: p.occupied_beds, tone: "green" },
              { label: "Reserved", value: p.reserved_beds, tone: "brass" },
              { label: "Free today", value: p.available_beds },
              { label: "Under repair", value: p.maintenance_beds },
              { label: "Occupancy", value: percent(p.occupancy_rate) },
            ]}
          />
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <KeyLegend />
            {!p.is_active && <Status value="inactive">Hidden from search</Status>}
            <p className="text-sm text-ink-soft">Select a key tag to see who has the bed, or to mark it under repair.</p>
          </div>
          <div className="space-y-5">
            {(p.buildings ?? []).map((b) => (
              <BuildingPanel key={b.id} building={b} onChanged={tree.refresh} onEditRoom={setEditRoom} onAddRoom={setAddOn} onBed={(bd, room) => setBed({ bed: bd, room })} />
            ))}
            {!p.buildings?.length && (
              <Panel>
                <p className="text-ink-soft">This property has no buildings yet. Add one to start laying out floors and rooms.</p>
              </Panel>
            )}
          </div>
          {hasRoute("/search") && (
            <div className="mt-6">
              <ButtonLink to="/search" variant="ghost">
                See it as tenants do
              </ButtonLink>
            </div>
          )}
          <RoomDialog open={Boolean(currentRoom)} room={currentRoom} onClose={() => setEditRoom(null)} onSaved={tree.refresh} />
          <RoomDialog open={Boolean(addOn)} floor={addOn} onClose={() => setAddOn(null)} onSaved={tree.refresh} />
          <BedDialog
            bed={currentBed}
            room={bedRoom}
            onClose={() => setBed(null)}
            onSaved={() => {
              setBed(null);
              tree.refresh();
            }}
          />
          <PropertyForm open={editing} initial={p} onClose={() => setEditing(false)} onSubmit={saveProperty} busy={busy === "edit"} />
          {user.role === "owner" && <ManagerDialog open={managerOpen} onClose={() => setManagerOpen(false)} property={p} onSaved={tree.refresh} />}
        </>
      )}
    </Async>
  );
}
