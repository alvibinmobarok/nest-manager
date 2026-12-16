// Feature 5: "Your room" on a tenant's home page, with the way to ask for a transfer.
import { useApi } from "../../lib/useApi";
import { hasRoute } from "../../lib/registry";
import { date } from "../../lib/format";
import { Async, ButtonLink, Money, Panel } from "../../components/ui";

export default function StayCard() {
  const stay = useApi("/api/transfers/my-stay");
  return (
    <Panel title="Your room">
      <Async state={stay}>
        {(s) =>
          s ? (
            <>
              <p className="font-display text-[1.7rem] leading-tight font-semibold">{s.bed_label}</p>
              <p className="text-ink-soft">{s.property_name}</p>
              <p className="mt-3 text-sm">
                {date(s.start_date)} to {date(s.end_date)}, <Money value={s.monthly_rent} /> a month
              </p>
              <ButtonLink to="/transfers" variant="ghost" size="sm" className="mt-3 -ml-3">
                Ask to move to another bed
              </ButtonLink>
            </>
          ) : (
            <>
              <p className="text-ink-soft">You don't have a room yet.</p>
              {hasRoute("/search") && (
                <ButtonLink to="/search" variant="primary" className="mt-4">
                  Find a room
                </ButtonLink>
              )}
            </>
          )
        }
      </Async>
    </Panel>
  );
}
