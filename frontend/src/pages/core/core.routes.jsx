// Core (foundation): sign-in, home page, account and administration.
import { lazy } from "react";
import { Link } from "react-router-dom";
import { House, MapPinOff, Timer, UsersRound } from "lucide-react";
import { Empty } from "../../components/ui";

const LoginPage = lazy(() => import("./LoginPage"));
const HomePage = lazy(() => import("./HomePage"));
const AccountPage = lazy(() => import("./AccountPage"));
const UsersPage = lazy(() => import("./UsersPage"));
const JobsPage = lazy(() => import("./JobsPage"));

function NotFound() {
  return (
    <Empty icon={MapPinOff} title="This page doesn't exist" action={<Link className="underline font-medium" to="/">Go to your home page</Link>}>
      The link may be old, or the module that owns it isn't installed yet.
    </Empty>
  );
}

export default {
  nav: [
    { label: "", order: 0, items: [{ to: "/", label: "Home", icon: House, end: true }] },
    {
      label: "Administration",
      order: 90,
      items: [
        { to: "/admin/users", label: "People", icon: UsersRound, roles: ["owner", "manager"] },
        { to: "/admin/jobs", label: "Scheduled jobs", icon: Timer, roles: ["owner"] },
      ],
    },
  ],
  publicRoutes: [{ path: "/login", element: <LoginPage /> }],
  routes: [
    { path: "/", element: <HomePage /> },
    { path: "/account", element: <AccountPage /> },
    { path: "/admin/users", element: <UsersPage />, roles: ["owner", "manager"] },
    { path: "/admin/jobs", element: <JobsPage />, roles: ["owner"] },
    { path: "*", element: <NotFound /> },
  ],
};
