"use client";

import { useSyncExternalStore } from "react";

/** Shared flag: is the API currently waking up? Set by <ServerStatus>, read by error notices. */
let waking = false;
const listeners = new Set<() => void>();

export function setServerWaking(value: boolean) {
  if (waking === value) return;
  waking = value;
  listeners.forEach((notify) => notify());
}

export function useServerWaking(): boolean {
  return useSyncExternalStore(
    (notify) => {
      listeners.add(notify);
      return () => listeners.delete(notify);
    },
    () => waking,
    () => false,
  );
}
