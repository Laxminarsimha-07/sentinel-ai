"use client";

/**
 * Data hooks. Each query has a stable key so screens share one cache:
 * creating a target refreshes every list of targets automatically.
 */
import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, API_URL, getAccessToken } from "./api";
import { useAuth } from "./auth";
import { SseParser } from "./sse";
import { TERMINAL_STATUSES, type AttackCategory, type Campaign, type TargetInput, type Verdict } from "./types";

export const keys = {
  targets: ["targets"] as const,
  campaigns: (targetId?: string) => ["campaigns", targetId ?? "all"] as const,
  campaign: (id: string) => ["campaign", id] as const,
  breakdown: (id: string) => ["campaign", id, "breakdown"] as const,
  results: (id: string, verdict?: Verdict, category?: AttackCategory) =>
    ["campaign", id, "results", verdict ?? "all", category ?? "all"] as const,
  attacks: (category?: AttackCategory) => ["attacks", category ?? "all"] as const,
};

/** Data requests only start once we know the user is signed in. */
function useSignedIn(): boolean {
  const { session, loading } = useAuth();
  return !loading && !!session;
}

export function useTargets() {
  const signedIn = useSignedIn();
  return useQuery({ queryKey: keys.targets, queryFn: api.listTargets, enabled: signedIn });
}

export function useCampaigns(targetId?: string) {
  const signedIn = useSignedIn();
  return useQuery({
    queryKey: keys.campaigns(targetId),
    queryFn: () => api.listCampaigns({ target_id: targetId }),
    enabled: signedIn,
    // Keep lists fresh while something is running.
    refetchInterval: (q) =>
      q.state.data?.items.some((c) => !TERMINAL_STATUSES.includes(c.status)) ? 5000 : false,
  });
}

export function useCampaign(id: string) {
  const signedIn = useSignedIn();
  return useQuery({ queryKey: keys.campaign(id), queryFn: () => api.getCampaign(id), enabled: signedIn });
}

export function useBreakdown(id: string, enabled = true) {
  const signedIn = useSignedIn();
  return useQuery({ queryKey: keys.breakdown(id), queryFn: () => api.breakdown(id), enabled: signedIn && enabled });
}

export function useResults(id: string, verdict?: Verdict, category?: AttackCategory) {
  const signedIn = useSignedIn();
  return useQuery({
    queryKey: keys.results(id, verdict, category),
    queryFn: () => api.results(id, { verdict, category }),
    enabled: signedIn,
  });
}

export function useAttacks(category?: AttackCategory) {
  const signedIn = useSignedIn();
  return useQuery({ queryKey: keys.attacks(category), queryFn: () => api.listAttacks({ category }), enabled: signedIn });
}

export function useCreateTarget() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: TargetInput) => api.createTarget(input),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.targets }),
  });
}

export function useUpdateTarget() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Partial<TargetInput> }) => api.updateTarget(id, input),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.targets }),
  });
}

export function useDeleteTarget() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteTarget(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: keys.targets });
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
}

export function useCreateCampaign() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.createCampaign,
    onSuccess: (campaign) => {
      qc.setQueryData(keys.campaign(campaign.id), campaign);
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
}

export function useCancelCampaign() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.cancelCampaign(id),
    onSuccess: (campaign) => {
      qc.setQueryData(keys.campaign(campaign.id), campaign);
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
}

/**
 * Follow a running campaign live over Server-Sent Events.
 * Progress events update the cached campaign; when it ends we refresh results.
 * The effect cleans up (aborts the stream) when the page is hidden or left.
 */
export function useCampaignStream(id: string, active: boolean) {
  const qc = useQueryClient();

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();

    (async () => {
      const token = await getAccessToken();
      const response = await fetch(`${API_URL}/api/v1/campaigns/${id}/stream`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        signal: controller.signal,
      });
      if (!response.ok || !response.body) return;

      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      const parser = new SseParser();
      let lastCompleted = -1;
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        for (const event of parser.push(value)) {
          if (event.event === "progress") {
            const campaign = JSON.parse(event.data) as Campaign;
            qc.setQueryData(keys.campaign(id), campaign);
            if (campaign.completed !== lastCompleted) {
              lastCompleted = campaign.completed;
              qc.invalidateQueries({ queryKey: ["campaign", id, "breakdown"] });
              qc.invalidateQueries({ queryKey: ["campaign", id, "results"] });
            }
          } else if (event.event === "done") {
            qc.invalidateQueries({ queryKey: ["campaign", id] });
            qc.invalidateQueries({ queryKey: ["campaigns"] });
          }
        }
      }
    })().catch((error: unknown) => {
      if (!(error instanceof DOMException && error.name === "AbortError")) {
        // Fall back to a normal refresh if the stream breaks.
        qc.invalidateQueries({ queryKey: ["campaign", id] });
      }
    });

    return () => controller.abort();
  }, [id, active, qc]);
}
