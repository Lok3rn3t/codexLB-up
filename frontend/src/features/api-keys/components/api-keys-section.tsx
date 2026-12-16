import { KeySquare } from "lucide-react";
import { lazy, useMemo } from "react";
import { useTranslation } from "react-i18next";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { AlertMessage } from "@/components/alert-message";
import { Button } from "@/components/ui/button";
import { useDialogState } from "@/hooks/use-dialog-state";
import { ApiKeyAuthToggle } from "@/features/api-keys/components/api-key-auth-toggle";
import { ApiKeyQuotaPrivacyToggle } from "@/features/api-keys/components/api-key-quota-privacy-toggle";
import { ApiKeyCreatedDialog } from "@/features/api-keys/components/api-key-created-dialog";
import { ApiKeyTable } from "@/features/api-keys/components/api-key-table";
import { ApiKeyResetDialog } from "@/features/api-keys/components/api-key-reset-dialog";
import { useAuthStore, usePermission } from "@/features/auth/hooks/use-auth";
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
  } = useApiKeys();

  const createDialog = useDialogState();
  const editDialog = useDialogState<ApiKey>();
  const deleteDialog = useDialogState<ApiKey>();
  const createdDialog = useDialogState<string>();
  const resetDialog = useDialogState<ApiKey[]>();
  const mayResetKeys = usePermission("api_keys:write");
  const canReset = useAuthStore((state) => state.canWrite) && mayResetKeys;

  const keys = apiKeysQuery.data ?? [];
  const limitedKeys = keys.filter((key) => key.limits.length > 0);
  const mutationBusy =
    disabled ||
    createMutation.isPending ||
    updateMutation.isPending ||
    deleteMutation.isPending ||
    regenerateMutation.isPending;
  const busy = mutationBusy || apiKeysQuery.isFetching;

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

  return (
    <section className="space-y-3 rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10">
            <KeySquare className="h-4 w-4 text-primary" aria-hidden="true" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">{t("apiKeys.section.title")}</h3>
            <p className="text-xs text-muted-foreground">{t("apiKeys.section.description")}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {canReset && limitedKeys.length > 1 ? (
            <Button variant="outline" size="sm" className="h-8 text-xs" disabled={busy} onClick={() => resetDialog.show(limitedKeys)}>
              {t("apiKeys.reset.bulk")}
            </Button>
          ) : null}
          <Button type="button" size="sm" className="h-8 text-xs" onClick={() => createDialog.show()} disabled={busy}>
            {t("apiKeys.section.createKey")}
          </Button>
        </div>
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

      <ApiKeyTable
        keys={keys}
        busy={busy}
        onEdit={(apiKey) => editDialog.show(apiKey)}
        onReset={canReset ? (key) => resetDialog.show([key]) : undefined}
        onDelete={(apiKey) => deleteDialog.show(apiKey)}
        onRegenerate={(apiKey) => {
          void regenerateMutation.mutateAsync(apiKey.id).then((result) => {
            createdDialog.show(result.key);
          });
        }}
      />

      {canReset && resetDialog.data ? (
        <ApiKeyResetDialog
          targets={resetDialog.data}
          keys={keys}
          disabled={mutationBusy}
          onClose={resetDialog.hide}
        />
      ) : null}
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
    </section>
  );
}
