import { Suspense } from "react";
import { AppShell } from "@/components/app-shell";

export default function AppLayout({ children }: LayoutProps<"/">) {
  // The shell reads the current URL (active nav item, login redirect), which is only
  // known at request time, so it streams in inside a Suspense boundary.
  return (
    <Suspense
      fallback={<div className="grid min-h-screen place-items-center text-sm text-muted">Loading…</div>}
    >
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
