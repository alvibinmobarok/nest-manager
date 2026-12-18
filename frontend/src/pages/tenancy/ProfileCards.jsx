// Feature 9: tenant documents waiting for a manager's check.
import { useApi } from "../../lib/useApi";
import { TaskRow } from "../../components/ui";

export function DocumentsTask() {
  const docs = useApi("/api/tenants", { verification: "pending" });
  return (
    <TaskRow count={docs.data?.length} to="/tenants">
      tenants have documents to check
    </TaskRow>
  );
}
