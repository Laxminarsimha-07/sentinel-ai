"use client";

import type { ReactNode } from "react";
import { AlertTriangle } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useServerWaking } from "@/lib/server-state";
import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-line-soft", className)} aria-hidden />;
}

/** An empty screen is an invitation to act: say what's missing and offer the next step. */
export function EmptyState({ title, body, action }: { title: string; body: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-[var(--radius-surface)] border border-dashed border-line bg-paper px-6 py-14 text-center">
      <h2 className="text-lg">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-muted">{body}</p>
      {action && <div className="mt-6 flex justify-center">{action}</div>}
    </div>
  );
}

/** Errors explain what happened and how to fix it. */
export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const waking = useServerWaking();
  // While the server is waking up, the banner already explains this; don't double up.
  if (waking && error instanceof ApiError && error.status === 0) return null;
  const message = error instanceof Error ? error.message : "Something went wrong.";
  return (
    <div role="alert" className="flex items-start gap-3 rounded-[var(--radius-surface)] border border-breach/30 bg-breach-soft px-4 py-3 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-breach" aria-hidden />
      <div className="flex-1">
        <p className="text-ink">{message}</p>
        {onRetry && (
          <button onClick={onRetry} className="mt-1 font-medium text-ink underline underline-offset-2">
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-[28px]">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-muted">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </header>
  );
}

export function Surface({ className, children }: { className?: string; children: ReactNode }) {
  return <section className={cn("rounded-[var(--radius-surface)] border border-line bg-paper", className)}>{children}</section>;
}
