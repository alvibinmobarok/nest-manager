// Feature 4: the key-board summary on the owner's and managers' home page.
import { Link } from "react-router-dom";
import { useApi } from "../../lib/useApi";
import { percent } from "../../lib/format";
import { Async, Panel } from "../../components/ui";
import { OccupancyStrip } from "./OccupancyStrip";

export default function BoardCard() {
  const properties = useApi("/api/properties");
  return (
    <Panel title="Key board" description="Beds across your properties today.">
      <Async state={properties}>
        {(list) =>
          list.length ? (
            <ul className="space-y-4">
              {list.map((p) => (
                <li key={p.id} className="grid sm:grid-cols-[minmax(0,12rem)_minmax(0,1fr)_auto] gap-x-5 gap-y-1 items-center">
                  <Link to={`/properties/${p.id}`} className="font-medium hover:underline truncate">
                    {p.name}
                  </Link>
                  <OccupancyStrip p={p} />
                  <span className="num text-2xl font-semibold text-right">{percent(p.occupancy_rate)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-ink-soft">No properties yet.</p>
          )
        }
      </Async>
    </Panel>
  );
}
