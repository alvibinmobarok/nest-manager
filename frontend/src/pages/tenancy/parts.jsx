import { ExternalLink } from "lucide-react";
import { api } from "../../lib/api";
import { useAction } from "../../lib/useApi";
import { Button, Status } from "../../components/ui";
import { CONTRACT_STATUS_TEXT } from "./shared";

export function ContractStatus({ contract }) {
  const value = contract.display_status ?? contract.status;
  return <Status value={value}>{CONTRACT_STATUS_TEXT[value] ?? value}</Status>;
}

/** Opens a private document through a short-lived signed link. */
export function OpenDocument({ doc }) {
  const [run, busy] = useAction();
  return (
    <Button
      size="sm"
      variant="ghost"
      icon={ExternalLink}
      busy={Boolean(busy)}
      onClick={async () => {
        const out = doc.url ? { ok: true, result: { url: doc.url } } : await run(() => api.get(`/api/tenant-documents/${doc.id}/url`));
        if (out.ok && out.result?.url) window.open(out.result.url, "_blank", "noopener");
      }}
    >
      Open
    </Button>
  );
}

export function Completeness({ value }) {
  return (
    <div className="flex items-center gap-3" title={`${value}% complete`}>
      <div className="h-2 w-24 rounded-full bg-line-soft overflow-hidden" aria-hidden>
        <div className={value >= 100 ? "h-full bg-green" : "h-full bg-brass-bright"} style={{ width: `${Math.min(100, value)}%` }} />
      </div>
      <span className="text-sm tabular-nums">{value}%</span>
    </div>
  );
}
