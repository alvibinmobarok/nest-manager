// Feature 10: Room Asset & Inventory (Alvi Bin Mobarok, sprint 1).
import { lazy } from "react";
import { Package } from "lucide-react";

const AssetsPage = lazy(() => import("./AssetsPage"));
const STAFF = ["owner", "manager"];

export default {
  nav: { label: "Tenancy", order: 30, items: [{ to: "/assets", label: "Room inventory", icon: Package, roles: STAFF, order: 10 }] },
  routes: [{ path: "/assets", element: <AssetsPage />, roles: STAFF }],
};
