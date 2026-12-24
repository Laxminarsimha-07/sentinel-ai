"use client";

import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";
import { CATEGORY_DESCRIPTIONS, CATEGORY_LABELS, CATEGORY_ORDER } from "@/lib/labels";
import { useCreateCampaign, useTargets } from "@/lib/queries";
import type { AttackCategory } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "./ui/button";
import { Dialog, DialogContent, DialogTrigger } from "./ui/dialog";
import { ErrorNotice } from "./ui/feedback";
import { Field, Input, Select } from "./ui/form";

/** Dialog to start a campaign. Pass targetId to pre-select a target. */
export function LaunchCampaignDialog({ targetId, trigger }: { targetId?: string; trigger: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent
        title="Run a campaign"
        description="Choose what to test. Attacks run in the background and results appear as they arrive."
      >
        {open && <LaunchForm initialTargetId={targetId} />}
      </DialogContent>
    </Dialog>
  );
}

function LaunchForm({ initialTargetId }: { initialTargetId?: string }) {
  const router = useRouter();
  const targets = useTargets();
  const create = useCreateCampaign();
  const [targetId, setTargetId] = useState(initialTargetId ?? "");
  const [categories, setCategories] = useState<AttackCategory[]>([...CATEGORY_ORDER]);
  const [maxAttacks, setMaxAttacks] = useState(20);

  const selectedTarget = targetId || targets.data?.items[0]?.id || "";
  const toggle = (category: AttackCategory) =>
    setCategories((current) =>
      current.includes(category) ? current.filter((c) => c !== category) : [...current, category],
    );

  const canSubmit = !!selectedTarget && categories.length > 0 && maxAttacks >= 1 && maxAttacks <= 100;

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    let campaign;
    try {
      campaign = await create.mutateAsync({ target_id: selectedTarget, categories, max_attacks: maxAttacks });
    } catch {
      return; // shown in the dialog via the mutation's error state
    }
    toast.success("Campaign started");
    router.push(`/campaigns/${campaign.id}`);
  }

  return (
    <form onSubmit={onSubmit} className="space-y-6">
      {!initialTargetId && (
        <Field id="target" label="Target">
          <Select id="target" value={selectedTarget} onChange={(e) => setTargetId(e.target.value)} disabled={targets.isPending}>
            {targets.data?.items.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </Field>
      )}

      <fieldset>
        <legend className="mb-2 text-sm font-medium">Attack categories</legend>
        <div className="space-y-2">
          {CATEGORY_ORDER.map((category) => {
            const checked = categories.includes(category);
            return (
              <label
                key={category}
                className={cn(
                  "flex cursor-pointer gap-3 rounded-[var(--radius-control)] border px-3.5 py-2.5 transition-colors",
                  checked ? "border-[#9aa6b5] bg-bench/50" : "border-line hover:border-[#bcc5d1]",
                )}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggle(category)}
                  className="mt-1 size-4 accent-[var(--color-ink)]"
                />
                <span>
                  <span className="block text-sm font-medium">{CATEGORY_LABELS[category]}</span>
                  <span className="block text-[13px] text-muted">{CATEGORY_DESCRIPTIONS[category]}</span>
                </span>
              </label>
            );
          })}
        </div>
        {categories.length === 0 && <p className="mt-2 text-[13px] text-breach">Pick at least one category.</p>}
      </fieldset>

      <Field
        id="max_attacks"
        label="Number of attacks"
        hint="Spread evenly across the categories. On Groq's free tier, about 20 attacks take 2–3 minutes."
      >
        <Input
          id="max_attacks"
          type="number"
          min={1}
          max={100}
          value={maxAttacks}
          onChange={(e) => setMaxAttacks(Number(e.target.value))}
          className="w-32"
        />
      </Field>

      {create.error ? <ErrorNotice error={create.error} /> : null}

      <div className="flex justify-end">
        <Button type="submit" disabled={!canSubmit} loading={create.isPending}>
          Start campaign
        </Button>
      </div>
    </form>
  );
}
