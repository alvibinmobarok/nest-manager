import { useState } from "react";
import { Play } from "lucide-react";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { Async, Button, PageHeader, Panel, Table } from "../../components/ui";

function clock(hour = 0, minute = 0) {
  const h = hour % 12 || 12;
  return `${h}:${String(minute).padStart(2, "0")} ${hour < 12 ? "am" : "pm"}`;
}

/** Turns the job's trigger settings (Dhaka time) into words. */
function describeSchedule(s) {
  if (!s || typeof s !== "object") return String(s ?? "—");
  if (s.minutes || s.hours || s.seconds) {
    const [n, unit] = s.minutes ? [s.minutes, "minute"] : s.hours ? [s.hours, "hour"] : [s.seconds, "second"];
    return n === 1 ? `Every ${unit}` : `Every ${n} ${unit}s`;
  }
  if (s.day !== undefined) {
    const d = Number(s.day);
    const suffix = d % 10 === 1 && d !== 11 ? "st" : d % 10 === 2 && d !== 12 ? "nd" : d % 10 === 3 && d !== 13 ? "rd" : "th";
    return `On the ${d}${suffix} of each month at ${clock(s.hour, s.minute)}`;
  }
  if (s.hour !== undefined) return `Every day at ${clock(s.hour, s.minute)}`;
  if (s.minute !== undefined) return `Every hour at ${String(s.minute).padStart(2, "0")} minutes past`;
  return JSON.stringify(s);
}

export default function JobsPage() {
  const jobs = useApi("/api/jobs");
  const [run, busy] = useAction();
  const [results, setResults] = useState({});

  async function runJob(name) {
    const out = await run(() => api.post(`/api/jobs/${name}/run`), { key: name, success: "Job finished" });
    if (out.ok) setResults((r) => ({ ...r, [name]: out.result.result }));
  }

  return (
    <>
      <PageHeader
        title="Scheduled jobs"
        description="Review the schedule and run a job manually when needed. All times are in Dhaka time."
      />
      <Panel padded={false}>
        <div className="px-5 py-3">
          <Async state={jobs}>
            {(rows) => (
              <Table
                rowKey="name"
                empty={<p className="py-4 text-ink-soft">No jobs are scheduled.</p>}
                rows={rows}
                columns={[
                  {
                    key: "name",
                    label: "Job",
                    render: (j) => (
                      <>
                        <div className="font-medium">{j.description}</div>
                        <div className="text-xs text-ink-soft">{j.name}</div>
                      </>
                    ),
                  },
                  { key: "schedule", label: "When (Dhaka time)", render: (j) => <span className="text-sm text-ink-soft">{describeSchedule(j.schedule)}</span> },
                  {
                    key: "result",
                    label: "Last run here",
                    render: (j) => (Object.hasOwn(results, j.name) ? <code className="text-xs break-all">{JSON.stringify(results[j.name])}</code> : <span className="text-ink-soft">—</span>),
                  },
                  {
                    key: "run",
                    label: "",
                    align: "right",
                    render: (j) => (
                      <Button size="sm" variant="secondary" icon={Play} disabled={Boolean(busy)} busy={busy === j.name} onClick={() => runJob(j.name)}>
                        Run now
                      </Button>
                    ),
                  },
                ]}
              />
            )}
          </Async>
        </div>
      </Panel>
    </>
  );
}
