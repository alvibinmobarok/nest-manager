// Feature 9: Tenant Profiles & Documents (Alvi Bin Mobarok, sprint 1).
import { lazy } from "react";
import { IdCard, UserRoundPen } from "lucide-react";
import { DocumentsTask } from "./ProfileCards";

const TenantProfilePage = lazy(() => import("./TenantProfilePage"));
const TenantsList = lazy(() => import("./TenantsPage").then((m) => ({ default: m.TenantsList })));
const TenantDetail = lazy(() => import("./TenantsPage").then((m) => ({ default: m.TenantDetail })));
const STAFF = ["owner", "manager"];

export default {
  nav: {
    label: "Tenancy",
    order: 30,
    items: [
      { to: "/profile/tenant", label: "Your profile", icon: UserRoundPen, roles: ["tenant"], order: 9 },
      { to: "/tenants", label: "Tenants", icon: IdCard, roles: STAFF, order: 9 },
    ],
  },
  routes: [
    { path: "/profile/tenant", element: <TenantProfilePage />, roles: ["tenant"] },
    { path: "/tenants", element: <TenantsList />, roles: STAFF },
    { path: "/tenants/:id", element: <TenantDetail />, roles: STAFF },
  ],
  tasks: [{ id: "documents-to-check", order: 9, roles: STAFF, Component: DocumentsTask }],
};
