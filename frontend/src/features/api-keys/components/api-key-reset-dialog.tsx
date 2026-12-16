import { useMutation, useQueryClient } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { updateApiKey } from "@/features/api-keys/api";
import type { ApiKey } from "@/features/api-keys/schemas";

const BATCH_SIZE = 4;

async function resetCounters(keys: ApiKey[]) {
  const failures: ApiKey[] = [];
  for (let i = 0; i < keys.length; i += BATCH_SIZE) {
    const batch = keys.slice(i, i + BATCH_SIZE);
    const results = await Promise.allSettled(batch.map((key) => updateApiKey(key.id, { resetUsage: true })));
    results.forEach((result, index) => {
      if (result.status === "rejected") failures.push(batch[index]);
    });
  }
  return failures;
}

type ResetDialogProps = {
  targets: ApiKey[];
  keys: ApiKey[];
  disabled: boolean;
  onClose: () => void;
};

export function ApiKeyResetDialog({ targets, keys, disabled, onClose }: ResetDialogProps) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState(() => new Set(targets.length === 1 ? [targets[0].id] : []));
  const [failure, setFailure] = useState<{ keys: ApiKey[]; succeeded: number } | null>(null);
  // Keep the operator's selection fixed across list refetches. Never add a
  // newly created key or silently replace a deleted one with a namesake.
  const liveIds = new Set(keys.filter((key) => key.limits.length > 0).map((key) => key.id));
  const choices = (failure?.keys ?? targets).filter((key) => liveIds.has(key.id));
  const confirmed = choices.filter((key) => selected.has(key.id));
  const reset = useMutation({
    mutationFn: resetCounters,
    retry: false,
    onSuccess: async (failed, attempted) => {
      const succeeded = attempted.length - failed.length;
      await queryClient.invalidateQueries({ queryKey: ["api-keys", "list"] });
      if (!failed.length) {
        toast.success(t("apiKeys.reset.success", { count: succeeded }));
        onClose();
        return;
      }
      setFailure({ keys: failed, succeeded: (failure?.succeeded ?? 0) + succeeded });
      setSelected(new Set(failed.map((key) => key.id)));
    },
  });
  const busy = disabled || reset.isPending;
  const allSelected = confirmed.length === choices.length;
  return (
    <Dialog open onOpenChange={(open) => { if (!open && !reset.isPending) onClose(); }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("apiKeys.reset.title")}</DialogTitle>
          <DialogDescription>{t("apiKeys.reset.description")}</DialogDescription>
        </DialogHeader>
        {failure ? (
          <div role="alert" className="space-y-1 text-sm text-destructive">
            <p>{t("apiKeys.reset.partial", { succeeded: failure.succeeded, failed: failure.keys.length })}</p>
            <p className="break-words">{failure.keys.map((key) => key.name).join(", ")}</p>
          </div>
        ) : null}
        {choices.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("apiKeys.reset.unavailable")}</p>
        ) : (
          <div className="min-w-0 rounded-md border">
            {choices.length > 1 ? (
              <label className="flex cursor-pointer items-center gap-2 border-b bg-muted/40 p-3 text-sm font-medium">
                <Checkbox
                  disabled={busy}
                  checked={allSelected ? true : confirmed.length ? "indeterminate" : false}
                  onCheckedChange={(checked) => setSelected(new Set(checked ? choices.map((key) => key.id) : []))}
                />
                {t("apiKeys.reset.selectAll")}
              </label>
            ) : null}
            <div className="max-h-[35dvh] divide-y overflow-y-auto">
              {choices.map((key) => (
                <label key={key.id} className="flex items-center gap-2 p-3 text-sm">
                  {choices.length > 1 || !selected.has(key.id) ? (
                    <Checkbox
                      aria-label={t("apiKeys.reset.select", { name: key.name })}
                      disabled={busy}
                      checked={selected.has(key.id)}
                      onCheckedChange={(checked) => setSelected((previous) => {
                        const next = new Set(previous);
                        if (checked) next.add(key.id);
                        else next.delete(key.id);
                        return next;
                      })}
                    />
                  ) : null}
                  <span className="min-w-0 flex-1 break-words font-medium">{key.name}</span>
                  <span className="font-mono text-xs text-muted-foreground">{key.keyPrefix}…</span>
                </label>
              ))}
            </div>
          </div>
        )}
        <DialogFooter>
          <Button variant="outline" disabled={reset.isPending} onClick={onClose}>{t("common.cancel")}</Button>
          <Button
            disabled={busy || confirmed.length === 0}
            onClick={() => reset.mutate(confirmed)}
          >
            <RotateCcw className="size-4" aria-hidden="true" />
            {t(failure ? "apiKeys.reset.retry" : "apiKeys.reset.confirm", { count: confirmed.length })}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
