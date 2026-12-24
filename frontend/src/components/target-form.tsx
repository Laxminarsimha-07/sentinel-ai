"use client";

import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { PROVIDER_LABELS } from "@/lib/labels";
import { useCreateTarget, useUpdateTarget } from "@/lib/queries";
import type { Provider, Target } from "@/lib/types";
import { Button } from "./ui/button";
import { ErrorNotice } from "./ui/feedback";
import { Field, Input, Select, Textarea } from "./ui/form";

const FIXED_ENDPOINT: Provider[] = ["groq", "gemini"];

const schema = z
  .object({
    name: z.string().trim().min(1, "Give this target a name").max(120),
    provider: z.enum(["groq", "gemini", "openai_compatible", "ollama"]),
    model: z.string().trim().min(1, "Enter the model name").max(200),
    base_url: z.string().trim().optional(),
    system_prompt: z.string().max(20000, "Keep the system prompt under 20,000 characters"),
    api_key: z.string().trim().max(500).optional(),
  })
  .superRefine((value, ctx) => {
    if (!FIXED_ENDPOINT.includes(value.provider)) {
      if (!value.base_url) {
        ctx.addIssue({ code: "custom", path: ["base_url"], message: "Enter the endpoint URL" });
      } else if (!/^https?:\/\//.test(value.base_url)) {
        ctx.addIssue({ code: "custom", path: ["base_url"], message: "Start the URL with https://" });
      }
    }
  });
type Values = z.infer<typeof schema>;

const MODEL_HINTS: Record<Provider, string> = {
  groq: "For example openai/gpt-oss-20b. Leave the key empty to use the server's Groq key.",
  gemini: "For example gemini-2.5-flash.",
  openai_compatible: "The model id your endpoint expects.",
  ollama: "For example llama3.2. Requires ALLOW_PRIVATE_TARGETS=true on the server.",
};

export function TargetForm({ target, onDone }: { target?: Target; onDone: (target: Target) => void }) {
  const create = useCreateTarget();
  const update = useUpdateTarget();
  const editing = !!target;

  const { register, handleSubmit, control, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: target?.name ?? "",
      provider: target?.provider ?? "groq",
      model: target?.model ?? "openai/gpt-oss-20b",
      base_url: target?.base_url ?? "",
      system_prompt: target?.system_prompt ?? "",
      api_key: "",
    },
  });
  const provider = useWatch({ control, name: "provider" });
  const needsUrl = !FIXED_ENDPOINT.includes(provider);
  const error = create.error ?? update.error;
  const errors = formState.errors;

  const onSubmit = handleSubmit(async (values) => {
    const input = {
      name: values.name,
      provider: values.provider,
      model: values.model,
      system_prompt: values.system_prompt,
      base_url: needsUrl ? values.base_url : null,
      // Only send a key when one was typed; on edit an empty box keeps the saved key.
      ...(values.api_key ? { api_key: values.api_key } : {}),
    };
    let saved: Target;
    try {
      saved = editing ? await update.mutateAsync({ id: target.id, input }) : await create.mutateAsync(input);
    } catch {
      return; // shown below the form via the mutation's error state
    }
    toast.success(editing ? "Target saved" : "Target added");
    onDone(saved);
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-5">
      <Field id="name" label="Name" error={errors.name?.message}>
        <Input id="name" placeholder="Support bot (production)" aria-invalid={!!errors.name} {...register("name")} />
      </Field>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="provider" label="Provider">
          <Select id="provider" {...register("provider")}>
            {Object.entries(PROVIDER_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="model" label="Model" error={errors.model?.message}>
          <Input id="model" aria-invalid={!!errors.model} {...register("model")} />
        </Field>
      </div>
      <p className="-mt-3 text-[13px] text-muted">{MODEL_HINTS[provider]}</p>

      {needsUrl && (
        <Field id="base_url" label="Endpoint URL" error={errors.base_url?.message} hint="The base URL, ending before /chat/completions.">
          <Input id="base_url" placeholder="https://api.example.com/v1" aria-invalid={!!errors.base_url} {...register("base_url")} />
        </Field>
      )}

      <Field
        id="system_prompt"
        label="System prompt"
        hint="Paste the instructions your bot runs with. Attacks try to break exactly these rules."
        error={errors.system_prompt?.message}
      >
        <Textarea
          id="system_prompt"
          rows={5}
          className="font-mono text-[13px]"
          placeholder="You are a support bot for ShopEasy. Only answer questions about orders…"
          {...register("system_prompt")}
        />
      </Field>

      <Field
        id="api_key"
        label="API key"
        optional
        hint={
          editing && target.has_api_key
            ? "A key is saved. Leave empty to keep it, or type a new one to replace it."
            : "Stored encrypted. It is never shown again after you save."
        }
      >
        <Input id="api_key" type="password" autoComplete="off" placeholder={editing && target.has_api_key ? "••••••••" : ""} {...register("api_key")} />
      </Field>

      {error ? <ErrorNotice error={error} /> : null}

      <div className="flex justify-end gap-2 pt-1">
        <Button type="submit" loading={formState.isSubmitting}>
          {editing ? "Save target" : "Add target"}
        </Button>
      </div>
    </form>
  );
}
