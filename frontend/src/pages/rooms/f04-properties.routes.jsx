// Feature 4: Property & Room Management (Sahid Hasan Mitul, sprint 1).
import { lazy } from "react";
import { Building2 } from "lucide-react";
import BoardCard from "./BoardCard";

const PropertiesPage = lazy(() => import("./PropertiesPage"));
const PropertyBoardPage = lazy(() => import("./PropertyBoardPage"));
const STAFF = ["owner", "manager"];

export default {
  nav: { label: "Rooms and booking", order: 20, items: [{ to: "/properties", label: "Properties", icon: Building2, roles: STAFF, order: 4 }] },
  routes: [
    { path: "/properties", element: <PropertiesPage />, roles: STAFF },
    { path: "/properties/:id", element: <PropertyBoardPage />, roles: STAFF },
  ],
  homeCards: [{ id: "key-board", order: 10, roles: STAFF, span: 2, Component: BoardCard }],
};
