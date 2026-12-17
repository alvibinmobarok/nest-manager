// #18 The full list of notifications.
import { Bell, CheckCheck, Trash2 } from "lucide-react";
import { api } from "../../lib/api";
import { useAction, useApi } from "../../lib/useApi";
import { useLive } from "../../lib/realtime";
import { humanize } from "../../lib/format";
import { Async, Button, Empty, PageHeader, Panel, Tabs, useTab } from "../../components/ui";
import { Item, useOpenNotification } from "./Notifications";

export default function NotificationsPage() {
  const [tab, setTab] = useTab("all");
  const list = useApi("/api/notifications", { unread_only: tab === "unread", limit: 100 });
  const [run, busy] = useAction();
  useLive(null, () => list.refresh(), { pollMs: 20000 });
  const openItem = useOpenNotification();

  async function readAll() {
    const out = await run(() => api.post("/api/notifications/read-all"), { key: "all", success: "All marked as read" });
    if (out.ok) list.refresh();
  }
  async function remove(n) {
    const out = await run(() => api.del(`/api/notifications/${n.id}`), { key: n.id });
    if (out.ok) list.setData((rows) => rows.filter((r) => r.id !== n.id));
  }

  const groups = {};
  for (const n of list.data ?? []) (groups[humanize(n.category)] ??= []).push(n);
  return (
    <>
      <PageHeader title="Notifications" actions={<Button variant="secondary" icon={CheckCheck} busy={busy === "all"} onClick={readAll}>Mark all as read</Button>} />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "all", label: "All" },
          { id: "unread", label: "Unread" },
        ]}
      />
      <Async state={list}>
        {(rows) =>
          rows.length ? (
            <div className="space-y-5">
              {Object.entries(groups).map(([category, items]) => (
                <Panel key={category} title={category} padded={false}>
                  <ul className="divide-y divide-line-soft">
                    {items.map((n) => (
                      <li key={n.id} className="flex items-stretch">
                        <div className="flex-1 min-w-0">
                          <Item n={n} onOpen={openItem} />
                        </div>
                        <Button variant="ghost" size="sm" icon={Trash2} className="self-center mr-3" aria-label={`Delete notification: ${n.title}`} busy={busy === n.id} onClick={() => remove(n)} />
                      </li>
                    ))}
                  </ul>
                </Panel>
              ))}
            </div>
          ) : (
            <Panel>
              <Empty icon={Bell} title={tab === "unread" ? "Nothing unread" : "No notifications yet"}>
                Bookings, bills, repairs and visitors send updates here.
              </Empty>
            </Panel>
          )
        }
      </Async>
    </>
  );
}
