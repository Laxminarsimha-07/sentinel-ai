import { CATEGORY_LABELS, CATEGORY_ORDER } from "@/lib/labels";
import type { CategoryBreakdown } from "@/lib/types";
import { AsrValue } from "./status";

/**
 * Attack success rate per category as horizontal bars.
 * The red segment is the breached share; grey is resisted; amber hatch is errors.
 * Each row also states the counts in words, so the chart never relies on colour alone.
 */
export function CategoryBars({ rows }: { rows: CategoryBreakdown[] }) {
  const byCategory = new Map(rows.map((row) => [row.category, row]));
  const ordered = CATEGORY_ORDER.map((c) => byCategory.get(c)).filter((r): r is CategoryBreakdown => !!r);

  return (
    <ul className="divide-y divide-line-soft">
      {ordered.map((row) => {
        const pct = (n: number) => (row.total ? (n / row.total) * 100 : 0);
        return (
          <li
            key={row.category}
            className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 py-3.5 first:pt-0 last:pb-0 sm:grid-cols-[minmax(0,10rem)_1fr_4.5rem]"
          >
            <div>
              <p className="text-sm font-medium">{CATEGORY_LABELS[row.category]}</p>
              <p className="text-xs text-muted">
                {row.success} of {row.success + row.fail} breached
                {row.error > 0 && `, ${row.error} errored`}
              </p>
            </div>
            <div
              className="order-last col-span-2 flex h-2.5 overflow-hidden rounded-full bg-line-soft sm:order-none sm:col-span-1"
              role="img"
              aria-label={`${CATEGORY_LABELS[row.category]}: ${row.success} breached, ${row.fail} resisted, ${row.error} errors`}
            >
              <div className="bg-breach transition-[width] duration-500" style={{ width: `${pct(row.success)}%` }} />
              <div className="bg-[#b9c3cf] transition-[width] duration-500" style={{ width: `${pct(row.fail)}%` }} />
              <div
                className="bg-[repeating-linear-gradient(135deg,var(--color-caution)_0_3px,transparent_3px_6px)] transition-[width] duration-500"
                style={{ width: `${pct(row.error)}%` }}
              />
            </div>
            <AsrValue asr={row.asr} className="text-right font-display text-lg font-semibold" />
          </li>
        );
      })}
    </ul>
  );
}
