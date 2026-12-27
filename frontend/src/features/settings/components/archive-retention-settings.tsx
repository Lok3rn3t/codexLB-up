import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { previewArchiveRetention } from "@/features/conversation-archive/api";
import type { ConversationArchiveSettingsProps } from "@/features/settings/components/conversation-archive-settings";
import { InheritBadge } from "@/features/settings/components/inherit-badge";
import { buildSettingsUpdateRequest } from "@/features/settings/payload";
import { ArchiveDaysSchema, ArchiveSizeSchema, type SettingsUpdateRequest } from "@/features/settings/schemas";

type Preview = Awaited<ReturnType<typeof previewArchiveRetention>>;

function size(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KiB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MiB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GiB`;
}

export function ArchiveRetentionSettings({ settings, busy, onSave }: ConversationArchiveSettingsProps) {
  const { t } = useTranslation();
  const [ageDraft, setAge] = useState<string | null>(String(settings.conversationArchiveRetentionDays));
  const [sizeDraft, setLimit] = useState<string | null>(String(settings.conversationArchiveMaxMib));
  const age = ageDraft ?? String(settings.provenance?.conversation_archive_retention_days?.default);
  const limit = sizeDraft ?? String(settings.provenance?.conversation_archive_max_mib?.default);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const disabled = busy || loading;
  const days = Number(age);
  const maxMib = Number(limit);
  const valid = /^\d+$/.test(age) && /^\d+$/.test(limit)
    && ArchiveDaysSchema.safeParse(days).success && ArchiveSizeSchema.safeParse(maxMib).success;
  const patch: Partial<SettingsUpdateRequest> = {};
  if (ageDraft === null) patch.conversationArchiveRetentionDays = null;
  else if (days !== settings.conversationArchiveRetentionDays) patch.conversationArchiveRetentionDays = days;
  if (sizeDraft === null) patch.conversationArchiveMaxMib = null;
  else if (maxMib !== settings.conversationArchiveMaxMib) patch.conversationArchiveMaxMib = maxMib;
  const changed = Object.keys(patch).length > 0;
  const off = days === 0 && maxMib === 0;
  const disabling = changed && off;

  const review = async () => {
    setLoading(true);
    setFailed(false);
    try {
      const result = await previewArchiveRetention(days, maxMib);
      setPreview(result);
      setConfirm(changed);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  };

  const save = () => {
    setConfirm(false);
    void onSave(buildSettingsUpdateRequest(settings, patch));
  };

  const summary = preview && (
    <p className="text-xs text-muted-foreground" role="status">
      {t("settings.archiveCleanup.estimate", {
        files: preview.removedFiles, total: preview.totalFiles,
        removed: size(preview.removedBytes), size: size(preview.totalBytes),
      })}
      {preview.errors ? ` ${t("settings.archiveCleanup.incomplete")}` : null}
    </p>
  );

  return (
    <div className="space-y-3 rounded-lg border p-3">
      <div className="space-y-1">
        <h4 className="text-sm font-medium">{t("settings.archiveCleanup.title")}</h4>
        <p className="text-xs text-muted-foreground">{t("settings.archiveCleanup.description")}</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {([
          ["conversation_archive_retention_days", "conversationArchiveRetentionDays", "days", age, setAge],
          ["conversation_archive_max_mib", "conversationArchiveMaxMib", "size", limit, setLimit],
        ] as const).map(([name, field, label, value, setValue]) => (
          <div key={field} className="space-y-1.5">
            <label htmlFor={field} className="text-xs font-medium">{t(`settings.archiveCleanup.${label}`)}</label>
            <Input
              id={field}
              inputMode="numeric"
              value={value}
              disabled={disabled}
              onChange={(event) => {
                setValue(event.target.value);
                setPreview(null);
                setFailed(false);
              }}
            />
            <InheritBadge
              settings={settings}
              name={name}
              field={field}
              busy={disabled}
              onSave={async () => {
                setPreview(null);
                setFailed(false);
                setValue(null);
              }}
            />
          </div>
        ))}
      </div>
      {!valid && <p className="text-xs text-destructive" role="alert">{t("settings.archiveCleanup.invalid")}</p>}
      {failed && <p className="text-xs text-destructive" role="alert">{t("settings.archiveCleanup.failed")}</p>}
      {!confirm && !changed && summary}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-muted-foreground">
          {t(off && !changed ? "settings.archiveCleanup.off" : "settings.archiveCleanup.hint")}
        </p>
        <Button
          type="button"
          size="sm"
          variant="outline"
          className="h-8 text-xs"
          disabled={!valid || disabled}
          onClick={disabling ? save : review}
        >
          {t(loading ? "settings.archiveCleanup.loading" : disabling ? "settings.archiveCleanup.disable"
            : changed ? "settings.archiveCleanup.review" : "settings.archiveCleanup.preview")}
        </Button>
      </div>
      <ConfirmDialog
        open={confirm}
        onOpenChange={setConfirm}
        title={t("settings.archiveCleanup.confirm")}
        description={t("settings.archiveCleanup.warning", { days, maxMib })}
        confirmDisabled={disabled || !valid}
        confirmLabel={t("settings.archiveCleanup.save")}
        onConfirm={save}
      >
        {summary}
      </ConfirmDialog>
    </div>
  );
}
