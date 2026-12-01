import { Badge } from "@/components/ui/Badge";
import type { ModuleStatus } from "@/lib/analysis";

export function ModuleStatusBadge({ status }: { status: ModuleStatus }) {
  if (status === "available") return <Badge tone="positive">Motorból számolva</Badge>;
  if (status === "partial") return <Badge tone="warning">Részben elérhető</Badge>;
  return <Badge>Nincs még összekötve</Badge>;
}
