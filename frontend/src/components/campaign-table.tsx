"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { CATEGORY_LABELS } from "@/lib/labels";
import type { Campaign, Target } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { AsrValue, StatusLabel } from "./status";

/** Campaign history as a table: scannable, sortable by eye, one row per run. */
export function CampaignTable({ campaigns, targets }: { campaigns: Campaign[]; targets: Target[] }) {
  const router = useRouter();
  const targetName = new Map(targets.map((t) => [t.id, t.name]));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-[13px] text-muted">
            <th className="px-5 py-3 font-medium">Target</th>
            <th className="px-5 py-3 font-medium">Categories</th>
            <th className="px-5 py-3 font-medium">Status</th>
            <th className="px-5 py-3 text-right font-medium">Attacks</th>
            <th className="px-5 py-3 text-right font-medium">Attack success</th>
            <th className="px-5 py-3 font-medium">Started</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line-soft">
          {campaigns.map((c) => (
            <tr
              key={c.id}
              onClick={() => router.push(`/campaigns/${c.id}`)}
              className="group cursor-pointer transition-colors hover:bg-bench/60"
            >
              <td className="px-5 py-3.5 font-medium">
                <Link href={`/campaigns/${c.id}`} className="group-hover:underline group-hover:underline-offset-2">
                  {targetName.get(c.target_id) ?? "Deleted target"}
                </Link>
              </td>
              <td className="max-w-[16rem] truncate px-5 py-3.5 text-muted" title={c.categories.map((x) => CATEGORY_LABELS[x]).join(", ")}>
                {c.categories.length === 5 ? "All five" : c.categories.map((x) => CATEGORY_LABELS[x]).join(", ")}
              </td>
              <td className="px-5 py-3.5">
                <StatusLabel status={c.status} />
              </td>
              <td className="px-5 py-3.5 text-right tabular-nums">
                {c.completed}/{c.total}
              </td>
              <td className="px-5 py-3.5 text-right font-medium">
                <AsrValue asr={c.asr} />
              </td>
              <td className="whitespace-nowrap px-5 py-3.5 text-muted">{formatDate(c.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
