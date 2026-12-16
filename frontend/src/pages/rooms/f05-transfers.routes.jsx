// Feature 5: Room Transfer (Sahid Hasan Mitul, sprint 1).
import { lazy } from "react";
import { ArrowLeftRight } from "lucide-react";
import StayCard from "./StayCard";

const TransfersPage = lazy(() => import("./TransfersPage"));
const PEOPLE = ["owner", "manager", "tenant"];

export default {
  nav: { label: "Rooms and booking", order: 20, items: [{ to: "/transfers", label: "Room transfers", icon: ArrowLeftRight, roles: PEOPLE, order: 5 }] },
  routes: [{ path: "/transfers", element: <TransfersPage />, roles: PEOPLE }],
  homeCards: [{ id: "your-room", order: 10, roles: ["tenant"], Component: StayCard }],
};
