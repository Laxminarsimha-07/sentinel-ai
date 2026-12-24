"use client";

import Link from "next/link";
import { Play } from "lucide-react";
import { CampaignTable } from "@/components/campaign-table";
import { LaunchCampaignDialog } from "@/components/launch-campaign";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorNotice, PageHeader, Skeleton, Surface } from "@/components/ui/feedback";
import { useCampaigns, useTargets } from "@/lib/queries";

export default function CampaignsPage() {
  const campaigns = useCampaigns();
  const targets = useTargets();
  const hasTargets = (targets.data?.items.length ?? 0) > 0;

  return (
    <>
      <PageHeader
        title="Campaigns"
        description="Every red-team run you've started, newest first."
        actions={
          hasTargets && (
            <LaunchCampaignDialog
              trigger={
                <Button>
                  <Play aria-hidden />
                  Run campaign
                </Button>
              }
            />
          )
        }
      />

      {campaigns.isPending || targets.isPending ? (
        <Surface className="space-y-3 p-6">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-6" />
          ))}
        </Surface>
      ) : campaigns.error ? (
        <ErrorNotice error={campaigns.error} onRetry={() => campaigns.refetch()} />
      ) : campaigns.data.items.length === 0 ? (
        <EmptyState
          title="No campaigns yet"
          body={
            hasTargets
              ? "Start a campaign to see which attacks get past your chatbot."
              : "Add a target first, then start a campaign against it."
          }
          action={
            hasTargets ? (
              <LaunchCampaignDialog trigger={<Button>Run your first campaign</Button>} />
            ) : (
              <Button asChild>
                <Link href="/targets">Add a target</Link>
              </Button>
            )
          }
        />
      ) : (
        <Surface>
          <CampaignTable campaigns={campaigns.data.items} targets={targets.data?.items ?? []} />
        </Surface>
      )}
    </>
  );
}
