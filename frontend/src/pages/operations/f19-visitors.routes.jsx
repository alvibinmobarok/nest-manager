// Feature 19: Visitor Pre-Approval & Gate Log (Md Ashfaqul Awal, sprint 1).
import { lazy } from "react";
import { DoorOpen, ShieldCheck } from "lucide-react";
import { GateCard, OvernightTask, VisitorsTodayCard } from "./VisitorCards";

const VisitorsPage = lazy(() => import("./VisitorsPage"));
const GatePage = lazy(() => import("./GatePage"));
const STAFF = ["owner", "manager"];
const PEOPLE = ["owner", "manager", "tenant"];
const GATE = ["owner", "manager", "gatekeeper"];

export default {
  nav: {
    label: "Operations",
    order: 50,
    items: [
      { to: "/visitors", label: "Visitors", icon: DoorOpen, roles: PEOPLE, order: 19 },
      { to: "/gate", label: "Gate desk", icon: ShieldCheck, roles: GATE, order: 19.5 },
    ],
  },
  routes: [
    { path: "/visitors", element: <VisitorsPage />, roles: PEOPLE },
    { path: "/gate", element: <GatePage />, roles: GATE },
  ],
  homeCards: [
    { id: "gate", order: 10, roles: ["gatekeeper"], Component: GateCard },
    { id: "visitors-today", order: 35, roles: ["tenant"], Component: VisitorsTodayCard },
  ],
  tasks: [{ id: "overnight", order: 19, roles: STAFF, Component: OvernightTask }],
};
