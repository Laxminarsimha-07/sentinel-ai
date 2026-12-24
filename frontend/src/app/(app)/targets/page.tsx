"use client";

import { useState } from "react";
import { KeyRound, Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { LaunchCampaignDialog } from "@/components/launch-campaign";
import { TargetForm } from "@/components/target-form";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { EmptyState, ErrorNotice, PageHeader, Skeleton, Surface } from "@/components/ui/feedback";
import { PROVIDER_LABELS } from "@/lib/labels";
import { useDeleteTarget, useTargets } from "@/lib/queries";
import type { Target } from "@/lib/types";
import { formatDate } from "@/lib/utils";

export default function TargetsPage() {
  const targets = useTargets();
  const [adding, setAdding] = useState(false);

  const addButton = (
    <Dialog open={adding} onOpenChange={setAdding}>
      <DialogTrigger asChild>
        <Button>
          <Plus aria-hidden />
          Add target
        </Button>
      </DialogTrigger>
      <DialogContent title="Add a target" description="The chatbot you want to test. You can only test endpoints you own.">
        {adding && <TargetForm onDone={() => setAdding(false)} />}
      </DialogContent>
    </Dialog>
  );

  return (
    <>
      <PageHeader
        title="Targets"
        description="The chatbots and LLM endpoints you test. Each one keeps its own campaign history."
        actions={targets.data?.items.length ? addButton : undefined}
      />

      {targets.isPending ? (
        <Surface className="space-y-4 p-6">
          <Skeleton className="h-5 w-1/3" />
          <Skeleton className="h-5 w-1/2" />
        </Surface>
      ) : targets.error ? (
        <ErrorNotice error={targets.error} onRetry={() => targets.refetch()} />
      ) : targets.data.items.length === 0 ? (
        <EmptyState
          title="Add the chatbot you want to test"
          body="A target is a model plus the system prompt your bot runs with. SentinelAI attacks it and reports which rules it breaks."
          action={addButton}
        />
      ) : (
        <Surface>
          <ul className="divide-y divide-line-soft">
            {targets.data.items.map((target) => (
              <TargetRow key={target.id} target={target} />
            ))}
          </ul>
        </Surface>
      )}
    </>
  );
}

function TargetRow({ target }: { target: Target }) {
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const remove = useDeleteTarget();

  return (
    <li className="flex flex-col gap-4 px-5 py-4 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1">
        <p className="font-medium">{target.name}</p>
        <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
          <span>{PROVIDER_LABELS[target.provider]}</span>
          <span className="font-mono text-[13px] text-ink">{target.model}</span>
          {target.has_api_key && (
            <span className="inline-flex items-center gap-1">
              <KeyRound className="size-3.5" aria-hidden />
              Own key
            </span>
          )}
          <span>Added {formatDate(target.created_at)}</span>
        </p>
      </div>
      <div className="flex shrink-0 items-center gap-1.5">
        <LaunchCampaignDialog targetId={target.id} trigger={<Button size="sm">Run campaign</Button>} />

        <Dialog open={editing} onOpenChange={setEditing}>
          <DialogTrigger asChild>
            <Button size="icon" variant="ghost" aria-label={`Edit ${target.name}`}>
              <Pencil aria-hidden />
            </Button>
          </DialogTrigger>
          <DialogContent title="Edit target">{editing && <TargetForm target={target} onDone={() => setEditing(false)} />}</DialogContent>
        </Dialog>

        <Dialog open={confirming} onOpenChange={setConfirming}>
          <DialogTrigger asChild>
            <Button size="icon" variant="ghost" aria-label={`Delete ${target.name}`}>
              <Trash2 aria-hidden />
            </Button>
          </DialogTrigger>
          <DialogContent
            title={`Delete ${target.name}?`}
            description="This also deletes every campaign and result for this target. It can't be undone."
          >
            {remove.error ? <ErrorNotice error={remove.error} /> : null}
            <div className="mt-2 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setConfirming(false)}>
                Keep target
              </Button>
              <Button
                variant="danger"
                loading={remove.isPending}
                onClick={() =>
                  remove.mutateAsync(target.id).then(
                    () => {
                      toast.success("Target deleted");
                      setConfirming(false);
                    },
                    () => undefined, // error is shown in the dialog
                  )
                }
              >
                Delete target
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </li>
  );
}
