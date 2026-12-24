"use client";

import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { AuthProvider } from "@/lib/auth";

let browserQueryClient: QueryClient | undefined;

function getQueryClient() {
  const make = () =>
    new QueryClient({
      defaultOptions: {
        queries: {
          staleTime: 15_000,
          retry: (failures, error) =>
            // Don't retry auth or validation problems; they won't fix themselves.
            failures < 2 && !(error instanceof Error && "status" in error && Number(error.status) < 500),
        },
      },
    });
  // Keep server renders isolated; reuse one client in the browser.
  if (typeof window === "undefined") return make();
  browserQueryClient ??= make();
  return browserQueryClient;
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={getQueryClient()}>
      <AuthProvider>
        {children}
        <Toaster
          position="bottom-right"
          toastOptions={{
            classNames: {
              toast: "!font-sans !rounded-[10px] !border-line !text-ink",
            },
          }}
        />
      </AuthProvider>
    </QueryClientProvider>
  );
}
