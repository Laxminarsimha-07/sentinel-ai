"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { Crosshair, LayoutGrid, Library, LogOut, Server } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { Logo } from "./logo";
import { ServerStatus } from "./server-status";

const NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutGrid },
  { href: "/targets", label: "Targets", icon: Server },
  { href: "/campaigns", label: "Campaigns", icon: Crosshair },
  { href: "/attacks", label: "Attack library", icon: Library },
];

/** Sends logged-out visitors to /login, then renders the app chrome. */
export function AppShell({ children }: { children: ReactNode }) {
  const { session, loading, signOut } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !session) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [loading, session, router, pathname]);

  if (loading || !session) {
    // The page is still rendered (hidden) so Next.js can prerender and validate it;
    // its data requests wait for a session (see useSignedIn in lib/queries.ts).
    return (
      <>
        <div className="grid min-h-screen place-items-center text-sm text-muted" aria-live="polite">
          Checking your session…
        </div>
        <div hidden>{children}</div>
      </>
    );
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[15rem_1fr]">
      <aside className="border-b border-line bg-paper lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between px-5 py-4 lg:py-6">
          <Logo href="/dashboard" />
          <button
            onClick={() => signOut().then(() => router.replace("/login"))}
            className="rounded-md p-2 text-muted hover:bg-bench hover:text-ink lg:hidden"
            aria-label="Log out"
          >
            <LogOut className="size-4" />
          </button>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-1 lg:flex-col lg:pb-0">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex shrink-0 items-center gap-3 rounded-[var(--radius-control)] px-3 py-2 text-sm transition-colors",
                  active ? "bg-ink text-white" : "text-muted hover:bg-bench hover:text-ink",
                )}
              >
                <Icon className="size-4" aria-hidden />
                {label}
              </Link>
            );
          })}
        </nav>
        <div className="hidden border-t border-line-soft px-5 py-4 lg:block">
          <p className="truncate text-sm text-ink" title={session.user.email}>
            {session.user.email}
          </p>
          <button
            onClick={() => signOut().then(() => router.replace("/login"))}
            className="mt-1 inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink"
          >
            <LogOut className="size-3.5" aria-hidden />
            Log out
          </button>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 lg:py-12">
        <ServerStatus />
        {children}
      </main>
    </div>
  );
}
