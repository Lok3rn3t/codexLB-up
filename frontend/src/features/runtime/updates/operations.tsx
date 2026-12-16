import { CheckCircle2, History, LoaderCircle, RotateCcw, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { useDateDisplayFormatStore } from "@/hooks/use-date-format";
import { formatDateTimeInline } from "@/utils/formatters";
import type { RecoveryPoint, UpdateAction, UpdateJob, UpdateStatus } from "./api";
import { storageSize } from "./storage-size";

function JobRow({ job }: { job: UpdateJob }) {
  const { t } = useTranslation();
  const format = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 py-2 text-xs">
      {job.status === "running" ? <LoaderCircle className="size-4 animate-spin text-primary" aria-hidden="true" />
        : job.status === "succeeded" && !job.cleanupIncomplete ? <CheckCircle2 className="size-4 text-emerald-600" aria-hidden="true" />
          : <TriangleAlert className="size-4 text-amber-600" aria-hidden="true" />}
      <span className="font-medium">{t(`updates.action.${job.action}`)}</span>
      {job.toVersion ? <span className="tabular-nums">{job.fromVersion} → {job.toVersion}</span> : null}
      <span className="text-muted-foreground">
        {job.status === "running" ? t(`updates.phase.${job.phase}`) : t(`updates.outcome.${job.status}`)}
      </span>
      <span className="text-muted-foreground sm:ml-auto">
        {formatDateTimeInline(job.finishedAt ?? job.startedAt, format)}
      </span>
      {job.cleanupIncomplete ? (
        <span className="basis-full text-amber-700 dark:text-amber-400">{t("updates.cleanupIncomplete")}</span>
      ) : null}
    </div>
  );
}

type HistoryProps = {
  status: UpdateStatus;
  disabled: boolean;
  onRestore: (point: RecoveryPoint) => void;
};

export function Operations({ status, disabled, onRestore }: HistoryProps) {
  const { t } = useTranslation();
  const format = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  return (
    <div className="grid min-w-0 gap-3 lg:grid-cols-2">
      <div className="min-w-0 rounded-lg border p-4">
        <h3 className="mb-1 flex items-center gap-2 text-sm font-semibold">
          <RotateCcw className="size-4 text-muted-foreground" aria-hidden="true" />{t("updates.points")}
        </h3>
        <div className="max-h-56 divide-y overflow-auto">
          {status.points.length ? status.points.map((point) => (
            <div key={point.id} className="flex flex-wrap items-center gap-x-2 gap-y-1 py-2 text-xs">
              <span className="font-medium">{point.version}</span>
              <span className="text-muted-foreground">{formatDateTimeInline(point.createdAt, format)}</span>
              <span className="text-muted-foreground">{storageSize(point.sizeBytes)}</span>
              {point.canRollback && status.availability === "ready" ? (
                <Button size="xs" variant="outline" className="sm:ml-auto" disabled={disabled}
                  aria-label={t("updates.restoreVersion", { version: point.version })}
                  onClick={() => onRestore(point)}>
                  {t("updates.action.rollback")}
                </Button>
              ) : !point.canRollback ? <span className="text-muted-foreground sm:ml-auto">{t("updates.backupOnly")}</span> : null}
            </div>
          )) : <p className="py-2 text-xs text-muted-foreground">{t("updates.noPoints")}</p>}
        </div>
      </div>
      <div className="min-w-0 rounded-lg border p-4">
        <h3 className="mb-1 flex items-center gap-2 text-sm font-semibold">
          <History className="size-4 text-muted-foreground" aria-hidden="true" />{t("updates.history")}
        </h3>
        <div className="max-h-56 divide-y overflow-auto">
          {status.history.length ? status.history.map((job) => <JobRow key={job.id} job={job} />)
            : <p className="py-2 text-xs text-muted-foreground">{t("updates.noHistory")}</p>}
        </div>
      </div>
    </div>
  );
}

export function ActiveOperation({ job }: { job: UpdateJob }) {
  const { t } = useTranslation();
  return (
    <div role="status" className="rounded-lg border border-primary/20 bg-primary/5 px-3 pb-3">
      <JobRow job={job} />
      {job.action !== "cleanup" ? <p className="text-xs text-muted-foreground">{t("updates.interruption")}</p> : null}
    </div>
  );
}

export type Confirmation = Exclude<UpdateAction, { kind: "check" }>;

export function ConfirmOperation({ action, disabled, confirm, cancel }: {
  action: Confirmation;
  disabled: boolean;
  confirm: () => void;
  cancel: () => void;
}) {
  const { t } = useTranslation();
  const [accepted, setAccepted] = useState(false);
  const version = action.kind === "install" ? action.version : action.kind === "rollback" ? action.point.version : "";
  const time = action.kind === "rollback" ? formatDateTimeInline(action.point.createdAt) : "";
  const schedule = action.kind === "policy" ? action.policy.scheduleUtc : null;
  const channel = action.kind === "policy" ? t(`updates.${action.policy.channel}`) : "";
  return (
    <ConfirmDialog open title={t(`updates.confirm.${action.kind}`, { version })}
      description={t(`updates.warning.${action.kind}`, {
        version, time, channel,
        schedule: schedule ? t("updates.dailyAt", { time: schedule }) : t("updates.asap"),
      })}
      confirmLabel={t(`updates.action.${action.kind}`)}
      confirmDisabled={disabled || (action.kind === "rollback" && !accepted)}
      onConfirm={confirm}
      onOpenChange={(open) => { if (!open) cancel(); }}>
      {disabled ? <p role="alert" className="text-sm text-destructive">{t("updates.changed")}</p> : null}
      {action.kind === "rollback" ? (
        <label className="flex items-start gap-2 text-sm font-medium">
          <Checkbox checked={accepted} onCheckedChange={(value) => setAccepted(value === true)} />
          {t("updates.dataLoss")}
        </label>
      ) : null}
    </ConfirmDialog>
  );
}
