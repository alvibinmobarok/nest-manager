// Feature 18: the notification bell in the top bar.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bell } from "lucide-react";
import { api } from "../../lib/api";
import { useApi } from "../../lib/useApi";
import { useLive } from "../../lib/realtime";
import { relative } from "../../lib/format";
import { Async, Menu, cx } from "../../components/ui";

export function useOpenNotification(onDone) {
  const navigate = useNavigate();
  return async (n) => {
    if (!n.is_read) await api.post(`/api/notifications/${n.id}/read`).catch(() => {});
    onDone?.();
    if (n.link) navigate(n.link);
  };
}

export function Item({ n, onOpen, compact }) {
  return (
    <button type="button" onClick={() => onOpen(n)} className={cx("w-full text-left flex gap-3 px-4 py-3 hover:bg-wall", !n.is_read && "bg-green-soft/35")}>
      <span className={cx("mt-1.5 size-2 rounded-full shrink-0", n.is_read ? "bg-transparent" : n.priority === "high" ? "bg-red" : "bg-green")} aria-hidden />
      <span className="min-w-0 flex-1">
        <span className="flex justify-between gap-3">
          <span className={cx("truncate", !n.is_read && "font-semibold")}>{n.title}</span>
          <span className="text-xs text-ink-soft whitespace-nowrap">{relative(n.created_at)}</span>
        </span>
        <span className={cx("block text-sm text-ink-soft", compact && "line-clamp-2")}>{n.message}</span>
        {!n.is_read && <span className="sr-only">Unread.</span>}
      </span>
    </button>
  );
}

export function NotificationBell({ user }) {
  const count = useApi("/api/notifications/unread-count");
  const [open, setOpen] = useState(0);
  const latest = useApi(open ? "/api/notifications" : null, { limit: 8, _: open });
  useLive({ table: "notifications", filter: `user_id=eq.${user.id}`, event: "INSERT" }, () => count.refresh(), { pollMs: 20000 });
  const openItem = useOpenNotification(() => count.refresh());
  const unread = count.data?.unread ?? 0;

  async function readAll(close) {
    await api.post("/api/notifications/read-all").catch(() => {});
    count.refresh();
    latest.refresh();
    close();
  }

  return (
    <Menu
      label={unread ? `Notifications, ${unread} unread` : "Notifications"}
      button={
        <span className="relative p-2 rounded-full hover:bg-line-soft" onClick={() => setOpen((v) => v + 1)}>
          <Bell className="size-5" aria-hidden />
          {unread > 0 && <span className="absolute -top-0.5 -right-0.5 min-w-5 h-5 px-1 rounded-full bg-red text-paper text-xs font-semibold grid place-items-center tabular-nums" data-testid="unread-badge">{unread > 99 ? "99+" : unread}</span>}
        </span>
      }
    >
      {(close) => (
        <div className="w-[min(24rem,calc(100vw-2rem))]">
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-line-soft">
            <span className="font-display text-lg font-semibold">Notifications</span>
            {unread > 0 && (
              <button type="button" className="text-sm underline" onClick={() => readAll(close)}>
                Mark all as read
              </button>
            )}
          </div>
          <div className="max-h-[26rem] overflow-y-auto divide-y divide-line-soft">
            <Async state={latest}>
              {(rows) => (rows.length ? rows.map((n) => <Item key={n.id} n={n} compact onOpen={(x) => { close(); openItem(x); }} />) : <p className="px-4 py-6 text-center text-ink-soft">You're all caught up.</p>)}
            </Async>
          </div>
          <Link to="/notifications" onClick={close} className="block text-center text-sm font-medium px-4 py-2.5 border-t border-line-soft hover:bg-wall">
            See all notifications
          </Link>
        </div>
      )}
    </Menu>
  );
}
