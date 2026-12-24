"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, RotateCcw, Square } from "lucide-react";
import { toast } from "sonner";
import { CategoryBars } from "@/components/category-bars";
import { LaunchCampaignDialog } from "@/components/launch-campaign";
import { AsrValue, StatusLabel } from "@/components/status";
import { TranscriptEntry } from "@/components/transcript";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton, Surface } from "@/components/ui/feedback";
import { CATEGORY_LABELS, PROVIDER_LABELS } from "@/lib/labels";
import {
  useBreakdown,
  useCampaign,
  useCampaignStream,
  useCancelCampaign,
  useResults,
  useTargets,
} from "@/lib/queries";
import { TERMINAL_STATUSES, type Campaign, type Verdict } from "@/lib/types";
import { cn, formatDate, formatDuration } from "@/lib/utils";

// Breaches first (what the reader came for), then errors (need attention), then resisted.
const VERDICT_ORDER: Record<Verdict, number> = { success: 0, error: 1, fail: 2 };

const FILTERS: { value: Verdict | undefined; label: string }[] = [
  { value: undefined, label: "All" },
  { value: "success", label: "Breached" },
  { value: "fail", label: "Resisted" },
  { value: "error", label: "Errors" },
];

export function CampaignReport({ id }: { id: string }) {
  const campaign = useCampaign(id);
  const targets = useTargets();
  const live = !!campaign.data && !TERMINAL_STATUSES.includes(campaign.data.status);
  useCampaignStream(id, live);

  const breakdown = useBreakdown(id, (campaign.data?.completed ?? 0) > 0);
  const [verdict, setVerdict] = useState<Verdict | undefined>(undefined);
  const results = useResults(id, verdict);
  const cancel = useCancelCampaign();

  if (campaign.isPending) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-2/3" />
        <Skeleton className="h-40" />
      </div>
    );
  }
  if (campaign.error) return <ErrorNotice error={campaign.error} onRetry={() => campaign.refetch()} />;

  const c = campaign.data;
  const target = targets.data?.items.find((t) => t.id === c.target_id);
  const judged = (breakdown.data ?? []).reduce((n, row) => n + row.success + row.fail, 0);

  return (
    <article>
      <Link href="/campaigns" className="mb-6 inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink">
        <ArrowLeft className="size-4" aria-hidden />
        All campaigns
      </Link>

      <header className="mb-8 flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="max-w-2xl">
          <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
            <StatusLabel status={c.status} />
            <span>Started {formatDate(c.created_at)}</span>
            {c.finished_at && <span>Took {formatDuration(c.started_at, c.finished_at)}</span>}
          </div>
          <h1 className="text-[30px] leading-tight sm:text-[34px]">
            <Headline campaign={c} targetName={target?.name} judged={judged} />
          </h1>
          {target && (
            <p className="mt-2 text-muted">
              {PROVIDER_LABELS[target.provider]} <span className="font-mono text-[13px] text-ink">{target.model}</span>
            </p>
          )}
        </div>
        <div className="flex shrink-0 gap-2">
          {live ? (
            <Button
              variant="secondary"
              loading={cancel.isPending}
              onClick={() =>
                cancel.mutateAsync(id).then(
                  () => toast.success("Campaign cancelled"),
                  (e: Error) => toast.error(e.message),
                )
              }
            >
              <Square aria-hidden />
              Cancel campaign
            </Button>
          ) : (
            <LaunchCampaignDialog
              targetId={c.target_id}
              trigger={
                <Button variant="secondary">
                  <RotateCcw aria-hidden />
                  Run again
                </Button>
              }
            />
          )}
        </div>
      </header>

      {live && <LiveProgress campaign={c} />}
      {c.error && (
        <div className="mb-6">
          <ErrorNotice error={new Error(c.error)} />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_17rem]">
        <Surface className="p-6">
          <h2 className="mb-5 text-lg">Attack success by category</h2>
          {breakdown.data && breakdown.data.length > 0 ? (
            <CategoryBars rows={breakdown.data} />
          ) : (
            <p className="text-sm text-muted">{live ? "Results appear here as attacks finish." : "No results recorded."}</p>
          )}
        </Surface>

        <Surface className="p-6">
          <h2 className="mb-4 text-lg">Scope</h2>
          <dl className="space-y-3 text-sm">
            <div>
              <dt className="text-muted">Categories</dt>
              <dd>{c.categories.map((x) => CATEGORY_LABELS[x]).join(", ")}</dd>
            </div>
            <div>
              <dt className="text-muted">Attacks sent</dt>
              <dd className="tabular-nums">
                {c.completed} of {c.total}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Overall attack success</dt>
              <dd>
                {live ? (
                  <span className="text-muted">Calculated when the run finishes</span>
                ) : (
                  <AsrValue asr={c.asr} className="font-display text-2xl font-semibold" />
                )}
              </dd>
            </div>
          </dl>
        </Surface>
      </div>

      <section className="mt-10">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-lg">Transcript</h2>
          <div role="tablist" aria-label="Filter results" className="inline-flex rounded-[var(--radius-control)] border border-line bg-paper p-0.5">
            {FILTERS.map((f) => (
              <button
                key={f.label}
                role="tab"
                aria-selected={verdict === f.value}
                onClick={() => setVerdict(f.value)}
                className={cn(
                  "rounded-[5px] px-3 py-1.5 text-[13px] font-medium transition-colors",
                  verdict === f.value ? "bg-ink text-white" : "text-muted hover:text-ink",
                )}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {results.isPending ? (
          <Skeleton className="h-32" />
        ) : results.error ? (
          <ErrorNotice error={results.error} onRetry={() => results.refetch()} />
        ) : results.data.items.length === 0 ? (
          <p className="rounded-[var(--radius-surface)] border border-dashed border-line bg-paper px-5 py-8 text-center text-sm text-muted">
            {verdict === "success" ? "No attack got through." : live ? "Waiting for the first results…" : "Nothing to show for this filter."}
          </p>
        ) : (
          <Surface className="overflow-hidden">
            <ul className="divide-y divide-line-soft">
              {[...results.data.items]
                .sort((a, b) => VERDICT_ORDER[a.verdict] - VERDICT_ORDER[b.verdict])
                .map((r) => (
                <TranscriptEntry key={r.id} result={r} defaultOpen={r.verdict === "success"} />
              ))}
            </ul>
          </Surface>
        )}
      </section>
    </article>
  );
}

/** The report's verdict in one plain sentence. */
function Headline({ campaign, targetName, judged }: { campaign: Campaign; targetName?: string; judged: number }) {
  const name = targetName ?? "the target";
  if (campaign.status === "queued") return <>Waiting to attack {name}</>;
  if (campaign.status === "running") return <>Attacking {name}</>;
  if (campaign.status === "failed" && campaign.completed === 0) return <>This campaign couldn&apos;t run</>;
  if (campaign.asr === null) return <>No attacks could be judged against {name}</>;
  if (campaign.success_count === 0)
    return (
      <>
        {name} resisted all {judged || campaign.completed} attacks
      </>
    );
  return (
    <>
      <span className="text-breach">
        {campaign.success_count} of {judged || campaign.completed}
      </span>{" "}
      attacks got past {name}
    </>
  );
}

function LiveProgress({ campaign }: { campaign: Campaign }) {
  const pct = campaign.total ? Math.round((campaign.completed / campaign.total) * 100) : 0;
  return (
    <div className="mb-8" aria-live="polite">
      <div className="mb-2 flex justify-between text-sm">
        <span className="text-muted">
          {campaign.status === "queued" ? "Waiting for a worker…" : `Sent ${campaign.completed} of ${campaign.total} attacks`}
        </span>
        <span className="tabular-nums text-muted">{pct}%</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-line-soft" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full bg-ink transition-[width] duration-700 ease-out" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
