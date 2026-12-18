// Feature 1: Room Search with Map & Real-Time Availability (Sahid Hasan Mitul, sprint 2).
import { lazy } from "react";
import { Search } from "lucide-react";

const SearchPage = lazy(() => import("./SearchPage"));
const RoomPage = lazy(() => import("./RoomPage"));
const PEOPLE = ["owner", "manager", "tenant"];

export default {
  nav: { label: "Rooms and booking", order: 20, items: [{ to: "/search", label: "Find a room", icon: Search, roles: PEOPLE, order: 1 }] },
  routes: [
    { path: "/search", element: <SearchPage />, roles: PEOPLE },
    { path: "/rooms/:id", element: <RoomPage />, roles: PEOPLE },
  ],
};
