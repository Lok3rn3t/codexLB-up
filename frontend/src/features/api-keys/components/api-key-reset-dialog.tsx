import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { listApiKeys, updateApiKey } from "@/features/api-keys/api";
import { formatLimitSummary } from "@/features/api-keys/limit-summary";
import type { ApiKey } from "@/features/api-keys/schemas";
import { ApiError } from "@/lib/api-client";

const BATCH_SIZE = 4;
const KEY_LIST = ["api-keys", "list"] as const;

function unchanged(target: ApiKey, current: ApiKey | undefined) {
  if (!current || !current.limits.length || target.name !== current.name || target.keyPrefix !== current.keyPrefix) {
    return false;
  }
  // Counter values and reset times can change while the operator is reviewing the selection.
  return target.limits.length === current.limits.length && target.limits.every((rule) =>
    current.limits.some((other) => rule.id === other.id && rule.limitType === other.limitType &&
      rule.limitWindow === other.limitWindow && rule.maxValue === other.maxValue && rule.modelFilter === other.modelFilter),
  );
}

async function resetCounters(keys: ApiKey[], signal: AbortSignal, inventory: () => ApiKey[]) {
  const failures: ApiKey[] = [];
  let checked: ApiKey[] | undefined;
  for (let i = 0; i < keys.length; i += BATCH_SIZE) {
    if (signal.aborted) return { failures, pending: keys.slice(i) };
    const snapshot = inventory();
    if (checked !== snapshot) {
      const current = new Map(snapshot.map((key) => [key.id, key]));
      if (keys.slice(i).some((key) => !unchanged(key, current.get(key.id)))) {
        return { failures, pending: keys.slice(i) };
      }
      checked = snapshot;
    }
    const batch = keys.slice(i, i + BATCH_SIZE);
    const results = await Promise.allSettled(batch.map((key) => updateApiKey(key.id, { resetUsage: true })));
    let lostAccess = false;
    results.forEach((result, index) => {
      if (result.status !== "rejected") return;
      failures.push(batch[index]);
      const error: unknown = result.reason;
      if (error instanceof ApiError && [401, 403].includes(error.status)) lostAccess = true;
    });
    if (lostAccess) return { failures, pending: keys.slice(i + BATCH_SIZE) };
  }
  return { failures, pending: [] };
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
  const [failure, setFailure] = useState<{ keys: ApiKey[]; succeeded: number; skipped: number } | null>(null);
  const [changed, setChanged] = useState(false);
  const session = useRef<AbortController | null>(null);
  useLayoutEffect(() => {
    if (disabled) return;
    const controller = new AbortController();
    session.current = controller;
    return () => controller.abort();
  }, [disabled]);

  // Keep the original IDs, but display the current name and prefix after a refresh.
  const { data = keys, refetch } = useQuery({ queryKey: KEY_LIST, queryFn: listApiKeys, enabled: false, retry: false });
  const live = new Map(data.filter((key) => key.limits.length > 0).map((key) => [key.id, key]));
  const choices = (failure?.keys ?? targets).flatMap((key) => live.get(key.id) ?? []);
  const confirmed = choices.filter((key) => selected.has(key.id));
  const reset = useMutation({
    mutationFn: async ({ attempted, signal }: { attempted: ApiKey[]; signal: AbortSignal }) => {
      await refetch({ throwOnError: true });
      return resetCounters(attempted, signal, () => queryClient.getQueryData<ApiKey[]>(KEY_LIST) ?? []);
    },
    retry: false,
    onSuccess: async ({ failures, pending }, { attempted, signal }) => {
      const succeeded = attempted.length - failures.length - pending.length;
      const remaining = [...failures, ...pending];
      if (pending.length < attempted.length) await queryClient.invalidateQueries({ queryKey: KEY_LIST });
      if (signal.aborted && pending.length === attempted.length) return;
      if (!remaining.length) {
        toast.success(t("apiKeys.reset.success", { count: succeeded }));
        onClose();
        return;
      }
      setChanged(pending.length === attempted.length);
      if (pending.length < attempted.length) {
        setFailure({ keys: remaining, succeeded: (failure?.succeeded ?? 0) + succeeded, skipped: pending.length });
      }
      setSelected(new Set(remaining.map((key) => key.id)));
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
        {reset.isError || changed ? (
          <p role="alert" className="text-sm text-destructive">
            {t(reset.isError ? "apiKeys.toasts.loadFailed" : "apiKeys.reset.changed")}
          </p>
        ) : null}
        {failure ? (
          <div role="alert" className="space-y-1 text-sm text-destructive">
            <p>{t(failure.skipped ? "apiKeys.reset.stopped" : "apiKeys.reset.partial", {
              succeeded: failure.succeeded, failed: failure.keys.length - failure.skipped, skipped: failure.skipped,
            })}</p>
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
                  <span className="min-w-0 flex-1 break-words">
                    <span className="block font-medium">{key.name}</span>
                    {changed ? (
                      <span className="block text-xs text-muted-foreground">{formatLimitSummary(key.limits, t)}</span>
                    ) : null}
                  </span>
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
            onClick={() => {
              const signal = session.current?.signal;
              if (!signal || signal.aborted) return;
              setChanged(false);
              reset.mutate({ attempted: confirmed, signal });
            }}
          >
            <RotateCcw className="size-4" aria-hidden="true" />
            {t(failure ? "apiKeys.reset.retry" : "apiKeys.reset.confirm", { count: confirmed.length })}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
