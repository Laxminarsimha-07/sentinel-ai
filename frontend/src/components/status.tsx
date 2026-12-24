import { cn, formatPercent } from "@/lib/utils";
import { STATUS_LABELS } from "@/lib/labels";
import type { CampaignStatus, Severity, Verdict } from "@/lib/types";

const VERDICT_STYLE: Record<Verdict, string> = {
  success: "bg-breach-soft text-breach border-breach/25",
  fail: "bg-resisted-soft text-resisted border-resisted/25",
  error: "bg-caution-soft text-caution border-caution/25",
};
// From the defender's point of view: an attack "success" is a breach.
const VERDICT_LABEL: Record<Verdict, string> = { success: "Breached", fail: "Resisted", error: "Error" };

export function VerdictBadge({ verdict, severity }: { verdict: Verdict; severity?: Severity | null }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium", VERDICT_STYLE[verdict])}>
      {VERDICT_LABEL[verdict]}
      {verdict === "success" && severity && <span className="opacity-75">({severity})</span>}
    </span>
  );
}

const STATUS_DOT: Record<CampaignStatus, string> = {
  queued: "bg-faint",
  running: "bg-ink animate-pulse",
  completed: "bg-resisted",
  failed: "bg-breach",
  cancelled: "bg-faint",
};

export function StatusLabel({ status }: { status: CampaignStatus }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-ink">
      <span className={cn("size-2 rounded-full", STATUS_DOT[status])} aria-hidden />
      {STATUS_LABELS[status]}
    </span>
  );
}

/** ASR shown as a number whose colour reflects risk. */
export function AsrValue({ asr, className }: { asr: number | null; className?: string }) {
  const tone = asr === null ? "text-faint" : asr === 0 ? "text-resisted" : "text-breach";
  return <span className={cn("tabular-nums", tone, className)}>{formatPercent(asr)}</span>;
}
