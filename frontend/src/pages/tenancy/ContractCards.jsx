// Feature 7: contract reminders on the home page.
import { Link } from "react-router-dom";
import { useApi } from "../../lib/useApi";
import { date } from "../../lib/format";
import { Async, ButtonLink, Panel, TaskRow } from "../../components/ui";

export function TenantContractCard() {
  const contracts = useApi("/api/contracts");
  return (
    <Panel title="Contract">
      <Async state={contracts}>
        {(list) => {
          const toSign = list.find((c) => c.status === "pending_acceptance");
          const active = list.find((c) => c.status === "active");
          if (toSign)
            return (
              <>
                <p>Your contract for {toSign.bed_label} is ready to sign.</p>
                <ButtonLink to={`/contracts/${toSign.id}`} variant="primary" className="mt-4">
                  Read and sign
                </ButtonLink>
              </>
            );
          if (active)
            return (
              <>
                <p className="num text-[2.6rem] leading-none font-semibold">{active.days_left}</p>
                <p className="text-sm text-ink-soft">days left, ends {date(active.end_date)}</p>
                <Link to={`/contracts/${active.id}`} className="inline-block mt-3 text-sm font-medium underline">
                  {active.display_status === "expiring" ? "Ask to renew" : "Open contract"}
                </Link>
              </>
            );
          return <p className="text-ink-soft">You'll get a contract to sign once a booking is confirmed.</p>;
        }}
      </Async>
    </Panel>
  );
}


/** For managers: stays that need a contract, and contracts ending soon. */
export function ContractTasks() {
  const pending = useApi("/api/contracts/pending-allocations");
  const active = useApi("/api/contracts", { status: "active" });
  return (
    <>
      <TaskRow count={pending.data?.length} to="/contracts">
        stays need a contract
      </TaskRow>
      <TaskRow count={active.data?.filter((c) => c.display_status === "expiring").length} to="/contracts?tab=active">
        contracts end within 30 days
      </TaskRow>
    </>
  );
}
