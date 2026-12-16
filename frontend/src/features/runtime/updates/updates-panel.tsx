import { ExternalLink, Package, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { AlertMessage } from "@/components/alert-message";
import { Button } from "@/components/ui/button";
import { useDateDisplayFormatStore } from "@/hooks/use-date-format";
import { formatDateTimeInline } from "@/utils/formatters";
import { UpdatePolicySchema, type UpdateAction, type UpdateStatus } from "./api";
import { ActiveOperation, ConfirmOperation, Operations, type Confirmation } from "./operations";
import { PolicyFields } from "./policy-fields";
import { storageSize } from "./storage-size";

const deployments = {
  compose: "Docker Compose", docker: "Docker", portainer: "Portainer",
  python: "Python", uv: "uv", helm: "Helm",
};

type Props = {
  status: UpdateStatus;
  busy: boolean;
  pending: UpdateAction["kind"] | null;
  execute: (action: UpdateAction) => void;
};

function stillAvailable(action: Confirmation, status: UpdateStatus) {
  if (action.kind === "install") return status.updateAvailable && status.latestVersion === action.version;
  if (action.kind === "rollback") {
    return status.points.some(({ id, version, createdAt, canRollback }) =>
      canRollback && id === action.point.id && version === action.point.version && createdAt === action.point.createdAt);
  }
  return true;
}

export function UpdatesPanel({ status, busy, pending, execute }: Props) {
  const { t } = useTranslation();
  const format = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  const [draft, setDraft] = useState(status.policy);
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const dirty = JSON.stringify(draft) !== JSON.stringify(status.policy);
  const ready = status.availability === "ready";
  const publicOnly = status.availability === "unconfigured" || status.availability === "authentication_required";
  const locked = busy || !!status.active;
  const disabled = locked || !ready || dirty;
  const version = status.updateAvailable ? status.latestVersion : null;
  const valid = UpdatePolicySchema.safeParse(draft).success;
  const save = () => {
    const next = { kind: "policy", policy: draft } as const;
    if (draft.autoUpdate && (!status.policy.autoUpdate || draft.channel !== status.policy.channel ||
        draft.scheduleUtc !== status.policy.scheduleUtc)) {
      setConfirmation(next);
    } else {
      execute(next);
    }
  };

  return (
    <div className="min-w-0 space-y-4 [overflow-wrap:anywhere]">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Package className="size-4 text-muted-foreground" aria-hidden="true" />
            <h3 className="text-sm font-semibold">Codex LB {status.currentVersion}</h3>
            {status.deployment ? <span className="rounded-md bg-muted px-2 py-1 text-xs">{deployments[status.deployment]}</span> : null}
            <span className="text-xs font-medium text-primary" role="status">
              {version ? t("updates.available", { version }) : t(status.latestVersion ? "updates.current" : "updates.unknown")}
            </span>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
            <span>{t(`updates.${status.policy.channel}`)} {status.latestVersion} · {status.checkedAt
              ? t("updates.checked", { time: formatDateTimeInline(status.checkedAt, format) })
              : t("updates.unchecked")}</span>
            <a className="inline-flex items-center gap-1 text-primary hover:underline"
              href={status.releaseUrl} target="_blank" rel="noopener noreferrer">
              {t("updates.notes")}<ExternalLink className="size-3" aria-hidden="true" />
            </a>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {ready || publicOnly ? (
            <Button variant="outline" size="sm" disabled={locked || dirty} onClick={() => execute({ kind: "check" })}>
              <RefreshCw aria-hidden="true" className={pending === "check" ? "animate-spin" : ""} />
              {t("updates.check")}
            </Button>
          ) : null}
          {ready && version ? (
            <Button size="sm" disabled={disabled} onClick={() => setConfirmation({ kind: "install", version })}>
              {t("updates.installVersion", { version })}
            </Button>
          ) : null}
        </div>
      </div>

      {!ready ? (
        <AlertMessage variant={status.availability === "recovery_required" ? "error" : "warning"}>
          {t(`updates.availability.${status.availability}`)}{" "}
          <a href="https://lok3rn3t.github.io/codexLB-up/updates/" target="_blank" rel="noopener noreferrer"
            className="underline underline-offset-2">{t("updates.setup")}</a>
        </AlertMessage>
      ) : null}
      {status.active ? <ActiveOperation job={status.active} /> : null}
      {ready ? (
        <>
          <PolicyFields policy={draft} disabled={locked} change={setDraft} />
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-muted-foreground">{t("updates.storage", { size: storageSize(status.storageBytes) })}</span>
              <Button size="sm" variant="outline" disabled={disabled} onClick={() => setConfirmation({ kind: "cleanup" })}>
                <Trash2 aria-hidden="true" />{t("updates.action.cleanup")}
              </Button>
            </div>
            {dirty ? (
              <div className="flex flex-wrap items-center gap-2">
                <span role="status" className="text-muted-foreground">{t(valid ? "updates.unsaved" : "updates.invalid")}</span>
                <Button size="sm" disabled={locked} variant="ghost" onClick={() => setDraft(status.policy)}>
                  {t("common.cancel")}
                </Button>
                <Button size="sm" disabled={locked || !valid} onClick={save}>{t("updates.save")}</Button>
              </div>
            ) : null}
          </div>
        </>
      ) : null}
      {ready || status.availability === "recovery_required" ? (
        <Operations status={status} disabled={disabled} onRestore={(point) => setConfirmation({ kind: "rollback", point })} />
      ) : null}
      {confirmation ? (
        <ConfirmOperation action={confirmation}
          disabled={!ready || locked || !stillAvailable(confirmation, status)}
          cancel={() => setConfirmation(null)}
          confirm={() => {
            setConfirmation(null);
            execute(confirmation);
          }} />
      ) : null}
    </div>
  );
}
