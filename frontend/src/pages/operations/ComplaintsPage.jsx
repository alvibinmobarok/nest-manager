// #20 Complaints: tenants raise them, managers answer; unanswered ones are
// escalated to the owner after a few days.
import { useState } from "react";
import { Megaphone, MessageSquareReply } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { dateTime, relative } from "../../lib/format";
import { Async, Button, Checkbox, Empty, Field, FormDialog, Input, PageHeader, Panel, Person, Select, Status, Tabs, Textarea, useForm, useTab } from "../../components/ui";
import { COMPLAINT_CATEGORIES, label } from "./shared";
import { Stars } from "./parts";

function NewComplaint({ open, onClose, onDone }) {
  const [form, set, setForm] = useForm({ category: "noise", subject: "", description: "" });
  const [run, busy] = useAction();
  return (
    <FormDialog
      open={open}
      onClose={onClose}
      title="Raise a complaint"
      description="The manager answers here. If there's no answer in 3 days, it goes to the owner."
      submitLabel="Send complaint"
      busy={Boolean(busy)}
      onSubmit={async () => {
        const out = await run(() => api.post("/api/complaints", form), { success: "Complaint sent" });
        if (out.ok) {
          setForm({ category: "noise", subject: "", description: "" });
          onDone();
        }
      }}
    >
      <Field label="About">
        <Select value={form.category} onChange={set("category")} options={COMPLAINT_CATEGORIES} />
      </Field>
      <Field label="Subject">
        <Input value={form.subject} onChange={set("subject")} required minLength={3} maxLength={150} />
      </Field>
      <Field label="What happened?">
        <Textarea value={form.description} onChange={set("description")} required minLength={10} rows={5} />
      </Field>
    </FormDialog>
  );
}

function RespondDialog({ complaint, onClose, onDone }) {
  const [response, setResponse] = useState("");
  const [resolve, setResolve] = useState(true);
  const [run, busy] = useAction();
  return (
    <FormDialog
      open={Boolean(complaint)}
      onClose={onClose}
      title="Reply to the complaint"
      description={complaint ? `${complaint.tenant.full_name}: ${complaint.subject}` : ""}
      submitLabel="Send reply"
      busy={Boolean(busy)}
      onSubmit={async () => {
        const out = await run(() => api.post(`/api/complaints/${complaint.id}/respond`, { response, resolve }), { success: resolve ? "Reply sent and complaint resolved" : "Reply sent" });
        if (out.ok) {
          setResponse("");
          onDone();
        }
      }}
    >
      {complaint && <blockquote className="border-l-[3px] border-line pl-3 text-ink-soft whitespace-pre-line">{complaint.description}</blockquote>}
      <Field label="Your reply">
        <Textarea value={response} onChange={(e) => setResponse(e.target.value)} required minLength={3} rows={4} />
      </Field>
      <Checkbox label="Mark as resolved" checked={resolve} onChange={(e) => setResolve(e.target.checked)} />
    </FormDialog>
  );
}

function Rate({ complaint, onDone }) {
  const [rating, setRating] = useState(0);
  const [feedback, setFeedback] = useState("");
  const [run, busy] = useAction();
  return (
    <form
      className="mt-3 flex flex-wrap items-center gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const out = await run(() => api.post(`/api/complaints/${complaint.id}/rate`, { rating, feedback: feedback || null }), { success: "Thanks for the feedback" });
        if (out.ok) onDone();
      }}
    >
      <span className="text-sm">How was this handled?</span>
      <Stars value={rating} onChange={setRating} />
      <Input value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Anything to add?" className="!py-1 !w-64" aria-label="Feedback" />
      <Button type="submit" size="sm" disabled={!rating} busy={Boolean(busy)}>
        Send
      </Button>
    </form>
  );
}

function ComplaintCard({ c, staff, onRespond, onChanged }) {
  return (
    <li className="bg-paper border border-line rounded-[var(--radius-panel)] p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-display text-[1.35rem] font-semibold leading-tight">{c.subject}</h2>
            <Status value={c.status} />
            {c.escalated && <Status value="escalated">Sent to owner</Status>}
          </div>
          <p className="text-sm text-ink-soft mt-0.5">
            {label(COMPLAINT_CATEGORIES, c.category)}, {c.property_name}, {relative(c.created_at)}
          </p>
        </div>
        {staff && <Person user={c.tenant} />}
      </div>
      <p className="mt-3 whitespace-pre-line max-w-[75ch]">{c.description}</p>
      {c.response && (
        <div className="mt-3 border-l-[3px] border-green pl-3">
          <p className="text-xs text-ink-soft">Manager's reply, {dateTime(c.responded_at)}</p>
          <p className="whitespace-pre-line">{c.response}</p>
        </div>
      )}
      {c.rating && (
        <p className="mt-3 flex items-center gap-2 text-sm">
          <Stars value={c.rating} /> {c.feedback}
        </p>
      )}
      {staff && c.status !== "resolved" && (
        <Button size="sm" icon={MessageSquareReply} className="mt-3" onClick={() => onRespond(c)}>
          Reply
        </Button>
      )}
      {!staff && c.status === "resolved" && !c.rating && <Rate complaint={c} onDone={onChanged} />}
    </li>
  );
}

export default function ComplaintsPage() {
  const { user } = useAuth();
  const staff = user.role !== "tenant";
  const complaints = useApi("/api/complaints");
  const [tab, setTab] = useTab(staff ? "open" : "all");
  const [adding, setAdding] = useState(false);
  const [responding, setResponding] = useState(null);
  const all = complaints.data ?? [];
  const filters = { open: (c) => c.status !== "resolved", escalated: (c) => c.escalated && c.status !== "resolved", resolved: (c) => c.status === "resolved", all: () => true };

  return (
    <>
      <PageHeader
        title="Complaints"
        description={staff ? "Reply within 3 days; after that the complaint is escalated to the owner." : "Tell the manager about anything that isn't right."}
        actions={!staff && <Button icon={Megaphone} onClick={() => setAdding(true)}>Raise a complaint</Button>}
      />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={
          staff
            ? [
                { id: "open", label: "Open", count: all.filter(filters.open).length },
                { id: "escalated", label: "Escalated", count: all.filter(filters.escalated).length, alert: all.some(filters.escalated) },
                { id: "resolved", label: "Resolved" },
              ]
            : [
                { id: "all", label: "All" },
                { id: "open", label: "Open" },
                { id: "resolved", label: "Resolved" },
              ]
        }
      />
      <Async state={complaints}>
        {() => {
          const rows = all.filter(filters[tab] ?? filters.all);
          return rows.length ? (
            <ul className="space-y-3">
              {rows.map((c) => (
                <ComplaintCard key={c.id} c={c} staff={staff} onRespond={setResponding} onChanged={complaints.refresh} />
              ))}
            </ul>
          ) : (
            <Panel>
              <Empty icon={Megaphone} title="No complaints here" />
            </Panel>
          );
        }}
      </Async>
      <NewComplaint open={adding} onClose={() => setAdding(false)} onDone={() => { setAdding(false); complaints.refresh(); }} />
      <RespondDialog complaint={responding} onClose={() => setResponding(null)} onDone={() => { setResponding(null); complaints.refresh(); }} />
    </>
  );
}
