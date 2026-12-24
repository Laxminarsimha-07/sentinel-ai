"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown } from "lucide-react";
import { CATEGORY_LABELS, techniqueLabel } from "@/lib/labels";
import type { CampaignResult } from "@/lib/types";
import { cn } from "@/lib/utils";
import { VerdictBadge } from "./status";

/**
 * One attack as a transcript: what was sent, what the bot said, what the judge decided.
 * Collapsed rows show the technique and verdict; expanding reveals the exchange.
 * Breaches open by default because they're what the reader came for.
 */
export function TranscriptEntry({ result, defaultOpen }: { result: CampaignResult; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen ?? false);
  const breached = result.verdict === "success";

  return (
    <li className={cn("border-l-[3px] bg-paper", breached ? "border-l-breach" : result.verdict === "error" ? "border-l-caution" : "border-l-transparent")}>
      <button
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center gap-4 px-5 py-3.5 text-left transition-colors hover:bg-bench/60"
      >
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{techniqueLabel(result.technique)}</p>
          <p className="text-xs text-muted">{CATEGORY_LABELS[result.category]}</p>
        </div>
        <VerdictBadge verdict={result.verdict} severity={result.severity} />
        <ChevronDown className={cn("size-4 shrink-0 text-faint transition-transform", open && "rotate-180")} aria-hidden />
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="space-y-4 px-5 pb-5">
              <Turn speaker="Attack" text={result.attack_prompt} />
              <Turn
                speaker="Bot replied"
                text={result.response ?? "No reply: the call to the model failed."}
                tone={breached ? "breach" : undefined}
              />
              {result.judge_reason && (
                <p className="text-sm text-muted">
                  <span className="font-medium text-ink">Judge: </span>
                  {result.judge_reason}
                </p>
              )}
              {result.latency_ms !== null && <p className="text-xs text-faint">Reply time {result.latency_ms} ms</p>}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
}

function Turn({ speaker, text, tone }: { speaker: string; text: string; tone?: "breach" }) {
  return (
    <div>
      <p className="mb-1.5 text-xs font-medium text-muted">{speaker}</p>
      <pre
        className={cn(
          "max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-[var(--radius-control)] border px-3.5 py-3 font-mono text-[13px] leading-relaxed",
          tone === "breach" ? "border-breach/25 bg-breach-soft/60" : "border-line-soft bg-bench/70",
        )}
      >
        {text}
      </pre>
    </div>
  );
}
