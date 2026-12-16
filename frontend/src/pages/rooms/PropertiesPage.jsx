// #4 Property list for owners and managers.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Building2, Plus } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { percent } from "../../lib/format";
import { Async, Button, Empty, PageHeader, Panel, Status } from "../../components/ui";
import { PropertyForm } from "./PropertyForm";
import { OccupancyStrip } from "./OccupancyStrip";

export default function PropertiesPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const properties = useApi("/api/properties");
  const [adding, setAdding] = useState(false);
  const [run, busy] = useAction();

  async function create(body) {
    const out = await run(() => api.post("/api/properties", body), { success: (p) => `${p.name} added` });
    if (out.ok) navigate(`/properties/${out.result.id}`);
  }

  return (
    <>
      <PageHeader
        title="Properties"
        description={user.role === "owner" ? "Every hostel and building you own. Open one to see its key board." : "The properties you manage."}
        actions={
          user.role === "owner" && (
            <Button icon={Plus} onClick={() => setAdding(true)}>
              Add property
            </Button>
          )
        }
      />
      <Async state={properties}>
        {(list) =>
          list.length ? (
            <ul className="grid gap-4 md:grid-cols-2">
              {list.map((p) => (
                <li key={p.id}>
                  <Link to={`/properties/${p.id}`} className="block bg-paper border border-line rounded-[var(--radius-panel)] p-5 hover:border-green group">
                    <div className="flex items-start justify-between gap-4">
                      <div className="min-w-0">
                        <h2 className="font-display text-[1.7rem] leading-tight font-semibold group-hover:underline">{p.name}</h2>
                        <p className="text-sm text-ink-soft">
                          {[p.area, p.city].filter(Boolean).join(", ")}. Managed by {p.manager?.full_name ?? "the owner"}.
                        </p>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="num text-[2.2rem] leading-none font-semibold">{percent(p.occupancy_rate)}</div>
                        <div className="text-xs text-ink-soft">occupied</div>
                      </div>
                    </div>
                    <div className="mt-4">
                      <OccupancyStrip p={p} />
                    </div>
                    {!p.is_active && <Status value="inactive" className="mt-3" />}
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <Panel>
              <Empty icon={Building2} title="No properties yet" action={user.role === "owner" && <Button icon={Plus} onClick={() => setAdding(true)}>Add property</Button>}>
                {user.role === "owner" ? "Add your first hostel or building, then its floors, rooms and beds." : "The owner hasn't assigned you a property yet."}
              </Empty>
            </Panel>
          )
        }
      </Async>
      <PropertyForm open={adding} onClose={() => setAdding(false)} onSubmit={create} busy={Boolean(busy)} />
    </>
  );
}
