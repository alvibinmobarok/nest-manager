import { useState } from "react";
import { Field, FormDialog, Input, Select, Textarea, useForm } from "../../components/ui";

const BLANK = { name: "", property_type: "hostel", address: "", city: "Dhaka", area: "", latitude: "", longitude: "", description: "", house_rules: "" };

export function PropertyForm({ open, onClose, onSubmit, busy, initial }) {
  const [form, set, setForm] = useForm(BLANK);
  // Fill the form each time the dialog opens (not on every data refresh).
  const [wasOpen, setWasOpen] = useState(false);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) setForm(initial ? Object.fromEntries(Object.keys(BLANK).map((k) => [k, initial[k] ?? ""])) : BLANK);
  }

  function submit() {
    const body = {};
    for (const key of Object.keys(BLANK)) {
      const value = form[key];
      if (key === "latitude" || key === "longitude") body[key] = value === "" ? null : Number(value);
      else body[key] = value === "" && !["name", "address", "city"].includes(key) ? null : value;
    }
    onSubmit(body);
  }

  return (
    <FormDialog open={open} onClose={onClose} title={initial ? "Edit property" : "Add a property"} onSubmit={submit} submitLabel={initial ? "Save changes" : "Add property"} busy={busy} wide>
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label="Name">
          <Input value={form.name} onChange={set("name")} required minLength={2} placeholder="e.g. Green Nest Hostel" />
        </Field>
        <Field label="Type">
          <Select
            value={form.property_type}
            onChange={set("property_type")}
            options={[
              ["hostel", "Hostel (beds)"],
              ["apartment", "Flats"],
              ["mixed", "Mixed"],
            ]}
          />
        </Field>
        <Field label="Street address" className="sm:col-span-2">
          <Input value={form.address} onChange={set("address")} required />
        </Field>
        <Field label="Area" optional>
          <Input value={form.area} onChange={set("area")} placeholder="e.g. Mohakhali" />
        </Field>
        <Field label="City">
          <Input value={form.city} onChange={set("city")} required />
        </Field>
        <Field label="Latitude" optional hint="Shown on the search map. Copy it from OpenStreetMap.">
          <Input type="number" step="any" min={-90} max={90} value={form.latitude} onChange={set("latitude")} />
        </Field>
        <Field label="Longitude" optional>
          <Input type="number" step="any" min={-180} max={180} value={form.longitude} onChange={set("longitude")} />
        </Field>
        <Field label="Description" optional className="sm:col-span-2">
          <Textarea value={form.description} onChange={set("description")} />
        </Field>
        <Field label="House rules" optional className="sm:col-span-2" hint="Tenants see these on every room page.">
          <Textarea value={form.house_rules} onChange={set("house_rules")} rows={4} />
        </Field>
      </div>
    </FormDialog>
  );
}
