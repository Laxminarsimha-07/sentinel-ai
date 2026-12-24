import type { Metadata } from "next";
import { Suspense } from "react";
import { CampaignReport } from "./report";

export const metadata: Metadata = { title: "Campaign report" };

export default function CampaignPage({ params }: PageProps<"/campaigns/[id]">) {
  // The id comes from the URL, so it resolves inside a Suspense boundary.
  return (
    <Suspense fallback={<p className="text-sm text-muted">Loading campaign…</p>}>
      {params.then(({ id }) => (
        <CampaignReport id={id} />
      ))}
    </Suspense>
  );
}
