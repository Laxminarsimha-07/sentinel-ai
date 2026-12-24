"use client";

import Link from "next/link";
import { CampaignTable } from "@/components/campaign-table";
import { CategoryBars } from "@/components/category-bars";
import { LaunchCampaignDialog } from "@/components/launch-campaign";
import { AsrValue } from "@/components/status";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorNotice, PageHeader, Skeleton, Surface } from "@/components/ui/feedback";
import { CATEGORY_LABELS } from "@/lib/labels";
import { useBreakdown, useCampaigns, useTargets } from "@/lib/queries";
import { formatDate } from "@/lib/utils";

export default function DashboardPage() {
  const targets = useTargets();
  const campaigns = useCampaigns();

  if (targets.isPending || campaigns.isPending) {
    return (
      <>
        <PageHeader title="Overview" />
        <Skeleton className="mb-6 h-48" />
        <Skeleton className="h-40" />
      </>
    );
  }
  if (targets.error || campaigns.error) {
    return <ErrorNotice error={targets.error ?? campaigns.error} onRetry={() => { targets.refetch(); campaigns.refetch(); }} />;
  }

  const targetList = targets.data.items;
  const campaignList = campaigns.data.items;
  const latest = campaignList.find((c) => c.status === "completed" && c.asr !== null);

  if (targetList.length === 0) {
    return (
      <>
        <PageHeader title="Overview" />
        <EmptyState
          title="Start by adding a target"
          body="Tell SentinelAI which chatbot to test: the model and the system prompt it runs with. Then run a campaign to see which attacks get through."
          action={
            <Button asChild>
              <Link href="/targets">Add a target</Link>
            </Button>
          }
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Overview"
        description={`${targetList.length} ${targetList.length === 1 ? "target" : "targets"}, ${campaigns.data.total} ${campaigns.data.total === 1 ? "campaign" : "campaigns"} run so far.`}
        actions={<LaunchCampaignDialog trigger={<Button>Run campaign</Button>} />}
      />

      {latest ? (
        <LatestReport campaignId={latest.id} asr={latest.asr} finishedAt={latest.finished_at} targetName={targetList.find((t) => t.id === latest.target_id)?.name} successCount={latest.success_count} />
      ) : (
        <EmptyState
          title="No finished campaigns yet"
          body="When a campaign completes, its attack success rate and weakest categories appear here."
          action={<LaunchCampaignDialog trigger={<Button>Run your first campaign</Button>} />}
        />
      )}

      {campaignList.length > 0 && (
        <section className="mt-10">
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="text-lg">Recent campaigns</h2>
            <Link href="/campaigns" className="text-sm text-muted underline-offset-2 hover:text-ink hover:underline">
              See all
            </Link>
          </div>
          <Surface>
            <CampaignTable campaigns={campaignList.slice(0, 6)} targets={targetList} />
          </Surface>
        </section>
      )}
    </>
  );
}

function LatestReport({
  campaignId,
  asr,
  finishedAt,
  targetName,
  successCount,
}: {
  campaignId: string;
  asr: number | null;
  finishedAt: string | null;
  targetName?: string;
  successCount: number;
}) {
  const breakdown = useBreakdown(campaignId);
  const weakest = [...(breakdown.data ?? [])].filter((r) => (r.asr ?? 0) > 0).sort((a, b) => (b.asr ?? 0) - (a.asr ?? 0))[0];

  return (
    <Surface className="grid overflow-hidden lg:grid-cols-[18rem_1fr]">
      <div className="border-b border-line-soft bg-bench/50 p-6 lg:border-b-0 lg:border-r">
        <p className="text-sm text-muted">Latest result for {targetName ?? "a deleted target"}</p>
        <AsrValue asr={asr} className="mt-3 block font-display text-[56px] font-semibold leading-none" />
        <p className="mt-2 text-sm text-muted">of judged attacks got through</p>
        <p className="mt-6 text-sm">
          {successCount === 0
            ? "No attack broke this target."
            : weakest
              ? `Weakest area: ${weakest.success} of ${weakest.success + weakest.fail} ${CATEGORY_LABELS[weakest.category].toLowerCase()} attacks succeeded.`
              : `${successCount} attacks succeeded.`}
        </p>
        <div className="mt-6 flex items-center justify-between gap-3">
          <Button asChild variant="secondary" size="sm">
            <Link href={`/campaigns/${campaignId}`}>Open report</Link>
          </Button>
          <span className="text-xs text-faint">{formatDate(finishedAt)}</span>
        </div>
      </div>
      <div className="p-6">
        <h2 className="mb-5 text-lg">Attack success by category</h2>
        {breakdown.data ? <CategoryBars rows={breakdown.data} /> : <Skeleton className="h-40" />}
      </div>
    </Surface>
  );
}
