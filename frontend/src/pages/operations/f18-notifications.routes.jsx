// Feature 18: Real-Time Notifications (Md Ashfaqul Awal, sprint 1).
import { lazy } from "react";
import { Bell } from "lucide-react";
import { NotificationBell } from "./Notifications";

const NotificationsPage = lazy(() => import("./NotificationsPage"));

export default {
  nav: { label: "Operations", order: 50, items: [{ to: "/notifications", label: "Notifications", icon: Bell, order: 18 }] },
  routes: [{ path: "/notifications", element: <NotificationsPage /> }],
  headerWidgets: [{ id: "notifications", order: 20, Component: NotificationBell }],
};
