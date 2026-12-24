"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useAuth } from "@/lib/auth";
import { Button } from "./ui/button";
import { Field, Input } from "./ui/form";
import { ErrorNotice } from "./ui/feedback";
import { Logo } from "./logo";

const schema = z.object({
  email: z.email("Enter a valid email address"),
  password: z.string().min(6, "Use at least 6 characters"),
});
type Values = z.infer<typeof schema>;

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const { session, signIn, signUp } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next")?.startsWith("/") ? params.get("next")! : "/dashboard";
  const [error, setError] = useState<unknown>(null);
  const [confirmSent, setConfirmSent] = useState<string | null>(null);

  const { register, handleSubmit, formState } = useForm<Values>({ resolver: zodResolver(schema) });

  useEffect(() => {
    if (session) router.replace(next);
  }, [session, next, router]);

  const onSubmit = handleSubmit(async ({ email, password }) => {
    setError(null);
    try {
      if (mode === "login") {
        await signIn(email, password);
      } else {
        const { needsConfirmation } = await signUp(email, password);
        if (needsConfirmation) setConfirmSent(email);
      }
    } catch (e) {
      setError(e);
    }
  });

  const isLogin = mode === "login";

  if (confirmSent) {
    return (
      <Shell>
        <h1 className="text-2xl">Check your inbox</h1>
        <p className="mt-2 text-muted">
          We sent a confirmation link to <span className="font-medium text-ink">{confirmSent}</span>. Open it, then
          come back and log in.
        </p>
        <Button asChild variant="secondary" className="mt-6 w-full">
          <Link href="/login">Go to log in</Link>
        </Button>
      </Shell>
    );
  }

  return (
    <Shell>
      <h1 className="text-2xl">{isLogin ? "Log in to SentinelAI" : "Create your account"}</h1>
      <p className="mt-1.5 text-sm text-muted">
        {isLogin ? "Pick up where your last campaign left off." : "Start testing your chatbot in a few minutes."}
      </p>

      <form onSubmit={onSubmit} noValidate className="mt-7 space-y-5">
        <Field id="email" label="Email" error={formState.errors.email?.message}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            autoFocus
            aria-invalid={!!formState.errors.email}
            {...register("email")}
          />
        </Field>
        <Field id="password" label="Password" error={formState.errors.password?.message}>
          <Input
            id="password"
            type="password"
            autoComplete={isLogin ? "current-password" : "new-password"}
            aria-invalid={!!formState.errors.password}
            {...register("password")}
          />
        </Field>
        {error ? <ErrorNotice error={error} /> : null}
        <Button type="submit" className="w-full" size="lg" loading={formState.isSubmitting}>
          {isLogin ? "Log in" : "Create account"}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        {isLogin ? "New to SentinelAI? " : "Already have an account? "}
        <Link href={isLogin ? "/signup" : "/login"} className="font-medium text-ink underline underline-offset-2">
          {isLogin ? "Create an account" : "Log in"}
        </Link>
      </p>
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <main className="grid min-h-screen place-items-center px-5 py-12">
      <div className="w-full max-w-sm">
        <Logo className="mb-10" />
        <div className="rounded-[var(--radius-surface)] border border-line bg-paper p-7">{children}</div>
      </div>
    </main>
  );
}
