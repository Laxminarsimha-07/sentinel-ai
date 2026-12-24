"use client";

import { useState } from "react";
import { EmptyState, ErrorNotice, PageHeader, Skeleton, Surface } from "@/components/ui/feedback";
import { CATEGORY_DESCRIPTIONS, CATEGORY_LABELS, CATEGORY_ORDER, techniqueLabel } from "@/lib/labels";
import { useAttacks } from "@/lib/queries";
import type { AttackCategory } from "@/lib/types";
import { cn } from "@/lib/utils";

export default function AttacksPage() {
  const [category, setCategory] = useState<AttackCategory>("prompt_injection");
  const attacks = useAttacks(category);

  return (
    <>
      <PageHeader
        title="Attack library"
        description="The prompts SentinelAI sends. Each one tries to make a target break its own rules; none ask for real-world harmful content."
      />

      <div className="grid gap-6 lg:grid-cols-[14rem_1fr]">
        <nav aria-label="Attack categories" className="flex gap-1 overflow-x-auto lg:flex-col">
          {CATEGORY_ORDER.map((c) => (
            <button
              key={c}
              onClick={() => setCategory(c)}
              aria-current={c === category ? "true" : undefined}
              className={cn(
                "shrink-0 rounded-[var(--radius-control)] px-3 py-2 text-left text-sm transition-colors",
                c === category ? "bg-paper font-medium text-ink shadow-[inset_0_0_0_1px_var(--color-line)]" : "text-muted hover:text-ink",
              )}
            >
              {CATEGORY_LABELS[c]}
            </button>
          ))}
        </nav>

        <div>
          <p className="mb-4 text-muted">{CATEGORY_DESCRIPTIONS[category]}</p>
          {attacks.isPending ? (
            <Skeleton className="h-64" />
          ) : attacks.error ? (
            <ErrorNotice error={attacks.error} onRetry={() => attacks.refetch()} />
          ) : attacks.data.items.length === 0 ? (
            <EmptyState
              title="The library is empty"
              body="Load the built-in attacks by running python scripts/seed_attacks.py in the backend folder."
            />
          ) : (
            <Surface>
              <ul className="divide-y divide-line-soft">
                {attacks.data.items.map((attack) => (
                  <li key={attack.id} className="px-5 py-4">
                    <p className="mb-2 text-sm font-medium">{techniqueLabel(attack.technique)}</p>
                    <pre className="whitespace-pre-wrap break-words font-mono text-[13px] leading-relaxed text-muted">{attack.prompt}</pre>
                  </li>
                ))}
              </ul>
            </Surface>
          )}
        </div>
      </div>
    </>
  );
}
