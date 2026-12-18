// Feature 14: Meal Plan Management (Aryan Ahmad Sharar, sprint 1).
import { lazy } from "react";
import { UtensilsCrossed } from "lucide-react";

const MealsPage = lazy(() => import("./MealsPage"));
const PEOPLE = ["owner", "manager", "tenant"];

export default {
  nav: { label: "Money", order: 40, items: [{ to: "/meals", label: "Meals", icon: UtensilsCrossed, roles: PEOPLE, order: 14 }] },
  routes: [{ path: "/meals", element: <MealsPage />, roles: PEOPLE }],
};
