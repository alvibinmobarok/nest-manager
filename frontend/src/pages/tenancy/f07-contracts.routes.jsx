// Feature 7: Tenancy Contracts & Renewal (Alvi Bin Mobarok, sprint 2).
import { lazy } from "react";
import { FileSignature } from "lucide-react";
import { ContractTasks, TenantContractCard } from "./ContractCards";

const ContractsPage = lazy(() => import("./ContractsPage"));
const ContractPage = lazy(() => import("./ContractPage"));
const STAFF = ["owner", "manager"];
const PEOPLE = ["owner", "manager", "tenant"];

export default {
  nav: { label: "Tenancy", order: 30, items: [{ to: "/contracts", label: "Contracts", icon: FileSignature, roles: PEOPLE, order: 7 }] },
  routes: [
    { path: "/contracts", element: <ContractsPage />, roles: PEOPLE },
    { path: "/contracts/:id", element: <ContractPage />, roles: PEOPLE },
  ],
  homeCards: [{ id: "contract", order: 20, roles: ["tenant"], Component: TenantContractCard }],
  tasks: [{ id: "contracts", order: 7, roles: STAFF, Component: ContractTasks }],
};
