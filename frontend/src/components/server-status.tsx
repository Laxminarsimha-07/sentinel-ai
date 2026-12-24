"use client";

import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { API_URL } from "@/lib/api";
import { setServerWaking } from "@/lib/server-state";

type State = "checking" | "up" | "waking";

async function ping(): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/api/v1/health`, { signal: AbortSignal.timeout(8000) });
    return response.ok;
  } catch {
    return false;
  }
}

/**
 * Free hosting puts the API to sleep after 15 idle minutes, and waking it takes about
 * a minute. Instead of showing errors, explain what's happening and retry until it's up.
 */
export function ServerStatus() {
  const [state, setState] = useState<State>("checking");
  const queryClient = useQueryClient();
  const wasDown = useRef(false);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;

    const check = async () => {
      const ok = await ping();
      if (cancelled) return;
      if (ok) {
        setState("up");
        setServerWaking(false);
        if (wasDown.current) queryClient.invalidateQueries(); // reload everything once it's back
        wasDown.current = false;
      } else {
        wasDown.current = true;
        setState("waking");
        setServerWaking(true);
        timer = setTimeout(check, 5000);
      }
    };
    check();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [queryClient]);

  if (state !== "waking") return null;
  return (
    <div role="status" className="mb-6 flex items-start gap-3 rounded-[var(--radius-surface)] border border-caution/30 bg-caution-soft px-4 py-3 text-sm">
      <Loader2 className="mt-0.5 size-4 shrink-0 animate-spin text-caution" aria-hidden />
      <p className="text-ink">
        Starting the SentinelAI server. On free hosting it sleeps when idle and takes about a minute to wake up.
        This page will refresh by itself.
      </p>
    </div>
  );
}
