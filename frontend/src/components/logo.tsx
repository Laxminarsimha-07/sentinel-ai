import Link from "next/link";
import { cn } from "@/lib/utils";

/** Mark: a closed square (the system under test) with one breached corner. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={cn("size-6", className)} aria-hidden>
      <path d="M3 3h12v4H7v10h10v-6h4v10H3z" fill="currentColor" />
      <rect x="17" y="3" width="4" height="4" fill="var(--color-breach)" />
    </svg>
  );
}

export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2.5 text-ink", className)}>
      <LogoMark />
      <span className="font-display text-[19px] font-semibold tracking-tight">SentinelAI</span>
    </Link>
  );
}
