import { KeySquare } from "lucide-react";
import { lazy, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { AlertMessage } from "@/components/alert-message";
import { Button } from "@/components/ui/button";
import { useDialogState } from "@/hooks/use-dialog-state";
import { ApiKeyAuthToggle } from "@/features/api-keys/components/api-key-auth-toggle";
import { ApiKeyQuotaPrivacyToggle } from "@/features/api-keys/components/api-key-quota-privacy-toggle";
import { ApiKeyCreatedDialog } from "@/features/api-keys/components/api-key-created-dialog";
import { ApiKeyTable } from "@/features/api-keys/components/api-key-table";
import { useApiKeys } from "@/features/api-keys/hooks/use-api-keys";
import type { ApiKey, ApiKeyCreateRequest, ApiKeyUpdateRequest } from "@/features/api-keys/schemas";
import { getErrorMessageOrNull } from "@/utils/errors";

const ApiKeyCreateDialog = lazy(() =>
  import("@/features/api-keys/components/api-key-create-dialog").then((m) => ({ default: m.ApiKeyCreateDialog })),
);
const ApiKeyEditDialog = lazy(() =>
  import("@/features/api-keys/components/api-key-edit-dialog").then((m) => ({ default: m.ApiKeyEditDialog })),
);

export type ApiKeysSectionProps = {
  apiKeyAuthEnabled: boolean;
  hideUpstreamQuotaFromApiKeys: boolean;
  disabled?: boolean;
  /** The auth and quota-privacy toggles are security settings (`security:write`). */
  policyControlsDisabled?: boolean;
  onApiKeyAuthEnabledChange: (enabled: boolean) => void;
  onHideUpstreamQuotaFromApiKeysChange: (enabled: boolean) => void;
};

export function ApiKeysSection({
  apiKeyAuthEnabled,
  hideUpstreamQuotaFromApiKeys,
  disabled = false,
  policyControlsDisabled = disabled,
  onApiKeyAuthEnabledChange,
  onHideUpstreamQuotaFromApiKeysChange,
}: ApiKeysSectionProps) {
  const { t } = useTranslation();
  const {
    apiKeysQuery,
    createMutation,
    updateMutation,
    deleteMutation,
    regenerateMutation,
    resetUsageMutation,
  } = useApiKeys();

  const createDialog = useDialogState();
  const editDialog = useDialogState<ApiKey>();
  const deleteDialog = useDialogState<ApiKey>();
  const createdDialog = useDialogState<string>();
  const resetDialog = useDialogState<ReadonlySet<string>>();
  const resetSession = useRef<AbortController | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [resetFailures, setResetFailures] = useState<{ id: string; message: string }[]>([]);

  const keys = apiKeysQuery.data ?? [];
  const keysWithLimits = keys.filter((key) => key.limits.length > 0);
  const selectedWithLimits = new Set(keysWithLimits.filter((key) => selectedIds.has(key.id)).map((key) => key.id));
  const resetTargets = (inventory: ApiKey[]) => {
    const ids = resetDialog.data;
    return disabled || !ids ? [] : inventory.filter((key) => ids.has(key.id) && key.limits.length > 0);
  };
  const confirmedKeys = resetTargets(keys);

  useLayoutEffect(() => {
    if (disabled || !resetDialog.open) return;
    const session = new AbortController();
    resetSession.current = session;
    return () => session.abort();
  }, [disabled, resetDialog.open]);

  const busy =
    disabled ||
    apiKeysQuery.isFetching ||
    createMutation.isPending ||
    updateMutation.isPending ||
    deleteMutation.isPending ||
    regenerateMutation.isPending ||
    resetUsageMutation.isPending;

  const mutationError = useMemo(
    () =>
      getErrorMessageOrNull(createMutation.error) ||
      getErrorMessageOrNull(updateMutation.error) ||
      getErrorMessageOrNull(deleteMutation.error) ||
      getErrorMessageOrNull(regenerateMutation.error),
    [createMutation.error, deleteMutation.error, regenerateMutation.error, updateMutation.error],
  );

  const handleCreate = async (payload: ApiKeyCreateRequest) => {
    const created = await createMutation.mutateAsync(payload);
    createdDialog.show(created.key);
  };

  const handleUpdate = async (payload: ApiKeyUpdateRequest) => {
    if (!editDialog.data) {
      return;
    }
    await updateMutation.mutateAsync({ keyId: editDialog.data.id, payload });
  };

  const toggleSelection = (id: string) => {
    setSelectedIds((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleResetUsage = async () => {
    const signal = resetSession.current?.signal;
    if (busy || !confirmedKeys.length || !signal || signal.aborted) return;
    const refreshed = await apiKeysQuery.refetch();
    if (signal.aborted || !refreshed.isSuccess) return;

    // A changed list needs another confirmation with the updated names and prefixes.
    const current = new Map(resetTargets(refreshed.data).map((key) => [key.id, key]));
    const changed = confirmedKeys.some(({ id, name, keyPrefix }) => {
      const key = current.get(id);
      return key?.name !== name || key.keyPrefix !== keyPrefix;
    });
    if (current.size !== confirmedKeys.length || changed) return;

    const failures = await resetUsageMutation.mutateAsync({ keyIds: confirmedKeys.map((key) => key.id), signal });
    setSelectedIds(new Set(failures.keys()));
    setResetFailures(confirmedKeys.flatMap((key) => {
      const failure = failures.get(key.id);
      return failure === undefined ? [] : [{ id: key.id, message: `${key.name}: ${failure}` }];
    }));
    resetDialog.hide();
  };

  return (
    <section className="space-y-3 rounded-xl border bg-card p-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10">
            <KeySquare className="h-4 w-4 text-primary" aria-hidden="true" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">{t("apiKeys.section.title")}</h3>
            <p className="text-xs text-muted-foreground">{t("apiKeys.section.description")}</p>
          </div>
        </div>
        <Button type="button" size="sm" className="h-8 text-xs" onClick={() => createDialog.show()} disabled={busy}>
          {t("apiKeys.section.createKey")}
        </Button>
      </div>

      <ApiKeyAuthToggle
        enabled={apiKeyAuthEnabled}
        disabled={busy || policyControlsDisabled}
        onChange={onApiKeyAuthEnabledChange}
      />

      <ApiKeyQuotaPrivacyToggle
        enabled={hideUpstreamQuotaFromApiKeys}
        disabled={busy || policyControlsDisabled}
        onChange={onHideUpstreamQuotaFromApiKeysChange}
      />

      {mutationError ? <AlertMessage variant="error">{mutationError}</AlertMessage> : null}
      {resetFailures.length > 0 ? (
        <AlertMessage variant="error">
          <span role="alert">
            {resetFailures.map(({ id, message }) => <span className="block" key={id}>{message}</span>)}
          </span>
        </AlertMessage>
      ) : null}
      {!disabled && keysWithLimits.length > 0 ? (
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            type="button" size="sm" variant="outline" disabled={busy}
            onClick={() => setSelectedIds(new Set(keysWithLimits.map((key) => key.id)))}
          >
            {t("apiKeys.resetUsage.selectAll")}
          </Button>
          {selectedWithLimits.size > 0 ? (
            <>
              <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => setSelectedIds(new Set())}>
                {t("apiKeys.resetUsage.clearSelection")}
              </Button>
              <Button type="button" size="sm" disabled={busy} onClick={() => resetDialog.show(selectedWithLimits)}>
                {t("apiKeys.resetUsage.resetSelected", { count: selectedWithLimits.size })}
              </Button>
            </>
          ) : null}
        </div>
      ) : null}

      <ApiKeyTable
        keys={keys}
        busy={busy}
        selectedIds={selectedWithLimits}
        onToggleSelection={!disabled && keysWithLimits.length > 0 ? toggleSelection : undefined}
        onResetUsage={disabled ? undefined : (key) => resetDialog.show(new Set([key.id]))}
        onEdit={(apiKey) => editDialog.show(apiKey)}
        onDelete={(apiKey) => deleteDialog.show(apiKey)}
        onRegenerate={(apiKey) => {
          void regenerateMutation.mutateAsync(apiKey.id).then((result) => {
            createdDialog.show(result.key);
          });
        }}
      />

      <ApiKeyCreateDialog
        open={createDialog.open}
        busy={createMutation.isPending}
        onOpenChange={createDialog.onOpenChange}
        onSubmit={handleCreate}
      />

      <ApiKeyEditDialog
        open={editDialog.open}
        busy={updateMutation.isPending}
        apiKey={editDialog.data}
        onOpenChange={editDialog.onOpenChange}
        onSubmit={handleUpdate}
      />

      <ApiKeyCreatedDialog
        open={createdDialog.open}
        apiKey={createdDialog.data}
        onOpenChange={createdDialog.onOpenChange}
      />

      <ConfirmDialog
        open={deleteDialog.open}
        title={t("apiKeys.deleteDialog.title")}
        description={t("apiKeys.deleteDialog.description")}
        confirmLabel={t("common.actions.delete")}
        onOpenChange={deleteDialog.onOpenChange}
        onConfirm={() => {
          if (!deleteDialog.data) {
            return;
          }
          void deleteMutation.mutateAsync(deleteDialog.data.id).finally(() => {
            deleteDialog.hide();
          });
        }}
      />
      <ConfirmDialog
        open={resetDialog.open}
        title={t("apiKeys.resetUsage.action")}
        description={confirmedKeys.length ? t("apiKeys.resetUsage.description") : t("common.states.unavailable")}
        confirmLabel={t("apiKeys.resetUsage.action")}
        confirmDisabled={busy || !confirmedKeys.length}
        keepOpenOnConfirm
        onOpenChange={(open) => {
          if (!resetUsageMutation.isPending) resetDialog.onOpenChange(open);
        }}
        onConfirm={() => void handleResetUsage()}
      >
        {apiKeysQuery.error ? <AlertMessage variant="error">{t("apiKeys.toasts.loadFailed")}</AlertMessage> : null}
        <ul className="max-h-40 list-disc overflow-y-auto pl-5 text-sm">
          {confirmedKeys.map((key) => <li key={key.id}>{key.name} ({key.keyPrefix})</li>)}
        </ul>
      </ConfirmDialog>
    </section>
  );
}
