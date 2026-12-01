/**
 * Lays out a PVM bridge as chart steps (positions only: every value is an engine output).
 */
import type { PvmBridge, PvmComponent } from "@/types/cri";

export const PVM_LABELS: Record<PvmComponent, string> = {
  price: "Árhatás",
  volume: "Volumenhatás",
  mix: "Mixhatás",
  new: "Új tételek",
  lost: "Megszűnt tételek",
  not_bridged: "Nem bontható",
};

export const PVM_ORDER: PvmComponent[] = ["price", "volume", "mix", "new", "lost", "not_bridged"];

export interface BridgeStep {
  key: string;
  label: string;
  kind: "total" | "delta";
  value: number;
  start: number;
  end: number;
}

/** Base total, the non-zero components, current total. Zero components are left out. */
export function bridgeSteps(bridge: PvmBridge): BridgeStep[] {
  const steps: BridgeStep[] = [
    { key: "base", label: "Alapidőszak", kind: "total", value: bridge.base_revenue_eur, start: 0, end: bridge.base_revenue_eur },
  ];
  let level = bridge.base_revenue_eur;
  for (const key of PVM_ORDER) {
    const value = bridge.components[key];
    if (!value) continue;
    const next = level + value;
    steps.push({ key, label: PVM_LABELS[key], kind: "delta", value, start: Math.min(level, next), end: Math.max(level, next) });
    level = next;
  }
  steps.push({ key: "current", label: "Összevetett időszak", kind: "total", value: bridge.current_revenue_eur, start: 0, end: bridge.current_revenue_eur });
  return steps;
}
