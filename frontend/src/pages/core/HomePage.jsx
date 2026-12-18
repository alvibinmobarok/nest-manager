import { Compass } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { allowed, homeCards, tasks } from "../../lib/registry";
import { TIMEZONE, date, todayISO } from "../../lib/format";
import { Empty, PageHeader, Panel, cx } from "../../components/ui";

function greeting() {
  const hour = Number(new Intl.DateTimeFormat("en-GB", { hour: "numeric", hourCycle: "h23", timeZone: TIMEZONE }).format(new Date()));
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export default function HomePage() {
  const { user } = useAuth();
  const cards = homeCards.filter((card) => allowed(card, user.role));
  const todo = tasks.filter((task) => allowed(task, user.role));
  const firstName = user.full_name.split(" ")[0];
  return (
    <>
      <PageHeader
        title={`${greeting()}, ${firstName}`}
        description={date(todayISO(), { weekday: "long", month: "long" })}
      />
      {cards.length || todo.length ? (
        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3 items-start">
          {todo.length > 0 && (
            <Panel title="Needs your attention" className="xl:col-start-3 xl:row-start-1">
              <ul className="space-y-2.5">
                {todo.map(({ id, Component }) => (
                  <Component key={id} user={user} />
                ))}
              </ul>
            </Panel>
          )}
          {cards.map(({ id, Component, span }) => (
            <div key={id} className={cx("min-w-0", span === 2 && "md:col-span-2", span === 3 && "md:col-span-2 xl:col-span-3")}>
              <Component user={user} />
            </div>
          ))}
        </div>
      ) : (
        <Empty icon={Compass} title="Nothing needs you right now">
          Use the menu to open a section.
        </Empty>
      )}
    </>
  );
}
