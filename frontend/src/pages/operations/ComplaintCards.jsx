// Feature 20: complaints waiting for a reply, on the managers' home page.
import { useApi } from "../../lib/useApi";
import { TaskRow } from "../../components/ui";

export function ComplaintsTask() {
  const complaints = useApi("/api/complaints");
  return (
    <TaskRow count={complaints.data?.filter((c) => c.status !== "resolved").length} to="/complaints">
      complaints waiting for a reply
    </TaskRow>
  );
}
