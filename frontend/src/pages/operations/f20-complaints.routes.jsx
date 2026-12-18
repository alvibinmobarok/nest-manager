// Feature 20: Complaints & Rule Violations (Md Ashfaqul Awal, sprint 2).
import { lazy } from "react";
import { Gavel, Megaphone } from "lucide-react";
import { ComplaintsTask } from "./ComplaintCards";

const ComplaintsPage = lazy(() => import("./ComplaintsPage"));
const ViolationsPage = lazy(() => import("./ViolationsPage"));
const STAFF = ["owner", "manager"];
const PEOPLE = ["owner", "manager", "tenant"];

export default {
  nav: {
    label: "Operations",
    order: 50,
    items: [
      { to: "/complaints", label: "Complaints", icon: Megaphone, roles: PEOPLE, order: 20 },
      { to: "/violations", label: "Rule violations", icon: Gavel, roles: PEOPLE, order: 20.5 },
    ],
  },
  routes: [
    { path: "/complaints", element: <ComplaintsPage />, roles: PEOPLE },
    { path: "/violations", element: <ViolationsPage />, roles: PEOPLE },
  ],
  tasks: [{ id: "complaints", order: 20, roles: STAFF, Component: ComplaintsTask }],
};
