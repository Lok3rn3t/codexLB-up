import { CalendarClock, HardDrive } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import type { UpdatePolicy } from "./api";

const selectStyle = "h-9 w-full rounded-md border border-input bg-background px-2 text-sm shadow-xs";
const limits = [
  ["keepVersions", 0, 10],
  ["keepBackups", 1, 100],
  ["backupDays", 1, 365],
] as const;

type Props = {
  policy: UpdatePolicy;
  disabled: boolean;
  change: (value: UpdatePolicy) => void;
};

export function PolicyFields({ policy, disabled, change }: Props) {
  const { t } = useTranslation();
  const set = (patch: Partial<UpdatePolicy>) => change({ ...policy, ...patch });
  return (
    <fieldset disabled={disabled} className="grid min-w-0 gap-3 text-xs lg:grid-cols-2">
      <div className="min-w-0 space-y-3 rounded-lg border p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <CalendarClock className="size-4 text-muted-foreground" aria-hidden="true" />
          {t("updates.installation")}
        </h3>
        <label className="flex items-center justify-between gap-2">
          {t("updates.autoUpdate")}
          <Switch checked={policy.autoUpdate} disabled={disabled}
            onCheckedChange={(autoUpdate) => set({ autoUpdate, scheduleUtc: policy.scheduleUtc || null })} />
        </label>
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="grid gap-1.5">
            {t("updates.channel")}
            <select className={selectStyle} value={policy.channel}
              onChange={(event) => set({ channel: event.target.value === "beta" ? "beta" : "stable" })}>
              <option value="stable">{t("updates.stable")}</option>
              <option value="beta">{t("updates.beta")}</option>
            </select>
          </label>
          <label className="grid gap-1.5">
            {t("updates.schedule")}
            <select className={selectStyle} disabled={!policy.autoUpdate}
              value={policy.scheduleUtc === null ? "asap" : "daily"}
              onChange={(event) => set({ scheduleUtc: event.target.value === "daily" ? "03:00" : null })}>
              <option value="asap">{t("updates.asap")}</option>
              <option value="daily">{t("updates.daily")}</option>
            </select>
          </label>
          {policy.scheduleUtc !== null ? (
            <label className="grid gap-1.5">
              {t("updates.time")}
              <Input type="time" disabled={!policy.autoUpdate} value={policy.scheduleUtc} required
                onChange={(event) => set({ scheduleUtc: event.target.value })} />
            </label>
          ) : null}
        </div>
        <p className="leading-5 text-muted-foreground">
          {t(policy.channel === "beta" ? "updates.betaHint" : "updates.stableHint")}
        </p>
      </div>

      <div className="min-w-0 space-y-3 rounded-lg border p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <HardDrive className="size-4 text-muted-foreground" aria-hidden="true" />
          {t("updates.retention")}
        </h3>
        <label className="flex items-center justify-between gap-2">
          {t("updates.autoCleanup")}
          <Switch checked={policy.autoCleanup} disabled={disabled} onCheckedChange={(autoCleanup) => set({ autoCleanup })} />
        </label>
        <div className="grid items-end gap-3 sm:grid-cols-3">
          {limits.map(([key, min, max]) => {
            const value = policy[key];
            return (
              <label key={key} className="grid gap-1.5">
                {t(`updates.${key}`)}
                <Input type="number" min={min} max={max} step={1} required
                  aria-invalid={!Number.isInteger(value) || value < min || value > max}
                  value={Number.isFinite(value) ? value : ""}
                  onChange={(event) => set({ [key]: event.target.valueAsNumber })} />
              </label>
            );
          })}
        </div>
        <p className="leading-5 text-muted-foreground">
          {t(policy.keepVersions === 0 ? "updates.noneKept" : "updates.limits")}
        </p>
      </div>
    </fieldset>
  );
}
