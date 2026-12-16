import { CalendarDays, ChevronDown, CircleAlert, Pencil, Route } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  AccountUpdateRequestSchema,
  type AccountSummary,
  type AccountUpdateRequest,
} from "@/features/accounts/schemas";
import { useDateDisplayFormatStore } from "@/hooks/use-date-format";
import { cn } from "@/lib/utils";
import { normalizeStatus } from "@/utils/account-status";
import { formatDateTimeInline, formatPercentNullable } from "@/utils/formatters";

type SavePreferences = (accountId: string, changes: AccountUpdateRequest) => Promise<unknown>;
type PanelProps = { account: AccountSummary; busy: boolean; onSave?: SavePreferences };
type Window = "primary" | "secondary";

function windows(account: AccountSummary) {
  const unavailable = account.reserveUnavailableWindows;
  return [
    {
      key: "primary",
      remaining: unavailable?.includes("primary") ? null : account.usage?.primaryRemainingPercent,
      reserve: account.reservePrimaryPercent ?? 0,
    },
    {
      key: "secondary",
      remaining: unavailable?.includes("secondary") ? null : account.usage?.secondaryRemainingPercent,
      reserve: account.reserveSecondaryPercent ?? 0,
    },
  ] as const;
}

export function AccountRoutingPanel({ account, busy, onSave }: PanelProps) {
  const { t } = useTranslation();
  const dateFormat = useDateDisplayFormatStore((s) => s.dateDisplayFormat);
  const [editing, setEditing] = useState(false);
  const block = account.routingBlock === "reserve" ? account.reserveBlock ?? "reserve" : account.routingBlock;
  const backoff = account.routingDeprioritizedUntil;
  const status = normalizeStatus(account.configuredStatus ?? account.status);
  const effective = normalizeStatus(account.status);

  return (
    <section aria-labelledby="account-routing-heading" className="min-w-0 space-y-3 rounded-lg border p-3 sm:p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 id="account-routing-heading" className="flex items-center gap-2 text-sm font-semibold">
          <Route className="size-4 text-muted-foreground" aria-hidden="true" />
          {t("accounts.routing.title")}
        </h3>
        {onSave ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={busy}
            aria-label={t("accounts.routing.edit")}
            onClick={() => setEditing(true)}
          >
            <Pencil className="size-3.5" aria-hidden="true" />
            {t("common.actions.edit")}
          </Button>
        ) : null}
      </div>
      <div className="space-y-1 text-xs leading-5">
        <div className={cn("flex items-baseline gap-2", block && "text-amber-700 dark:text-amber-300")}>
          <span className={cn("size-2 shrink-0 rounded-full", block ? "bg-amber-500" : "bg-emerald-500")} />
          <p>
            {block ? t(`accounts.routing.reason.${block}`) : t("accounts.routing.noBlock")}
            {account.routingBlockedUntil ? (
              <> {t("accounts.routing.until", { time: formatDateTimeInline(account.routingBlockedUntil, dateFormat) })}</>
            ) : null}
          </p>
        </div>
        {backoff ? (
          <p className="pl-4 text-muted-foreground">
            {t(`accounts.routing.backoff.${account.routingDeprioritizedReason ?? "overload"}`, {
              time: formatDateTimeInline(backoff, dateFormat),
            })}
          </p>
        ) : null}
        {status !== effective ? (
          <p className="pl-4 text-muted-foreground">
            {t("accounts.routing.status", {
              stored: t(`common.status.${status}`),
              effective: t(`common.status.${effective}`),
            })}
          </p>
        ) : null}
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        {windows(account).map(({ key, remaining, reserve }) => {
          const unknown = remaining == null || account.reserveBlock === `${key}_unavailable`;
          const reached = reserve > 0 && remaining != null && remaining <= reserve;
          return (
            <div key={key} className="min-w-0 space-y-1.5 rounded-md bg-muted/50 p-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
                <span className="font-medium">{t(`accounts.routing.${key}`)}</span>
                <span className="tabular-nums text-muted-foreground">
                  {reserve ? t("accounts.routing.reserved", { percent: reserve }) : t("accounts.routing.off")}
                </span>
              </div>
              {unknown ? (
                <p className="text-muted-foreground">{t("accounts.routing.noSample")}</p>
              ) : (
                <>
                  <div className="flex h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden="true">
                    <span className="bg-muted-foreground/35" style={{ width: `${100 - remaining}%` }} />
                    <span className="bg-primary/80" style={{ width: `${Math.max(0, remaining - reserve)}%` }} />
                    <span className="bg-amber-500" style={{ width: `${Math.min(remaining, reserve)}%` }} />
                  </div>
                  <p className="tabular-nums text-muted-foreground">
                    {t("accounts.routing.usage", {
                      used: formatPercentNullable(100 - remaining, 2),
                      remaining: formatPercentNullable(remaining, 2),
                    })}
                  </p>
                  {reserve > 0 ? (
                    <p className={cn("tabular-nums", reached && "text-amber-700 dark:text-amber-300")}>
                      {t("accounts.routing.available", { value: formatPercentNullable(Math.max(0, remaining - reserve), 2) })}
                    </p>
                  ) : null}
                </>
              )}
            </div>
          );
        })}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="inline-flex items-center gap-1.5 text-muted-foreground">
          <CalendarDays className="size-3.5" aria-hidden="true" />
          {t("accounts.routing.expiry")}
        </span>
        {account.subscriptionExpiresOn ? (
          <time className="font-medium tabular-nums" dateTime={account.subscriptionExpiresOn}>
            {account.subscriptionExpiresOn}
          </time>
        ) : (
          <span className="text-muted-foreground">{t("accounts.routing.unset")}</span>
        )}
      </div>
      <details className="group border-t pt-2.5 text-xs">
        <summary className="flex cursor-pointer list-none items-center gap-1.5 font-medium">
          <ChevronDown className="size-3.5 transition-transform group-open:rotate-180" aria-hidden="true" />
          {t("accounts.routing.why")}
        </summary>
        <div className="mt-2 space-y-1.5 leading-5 text-muted-foreground">
          <p>{t("accounts.routing.scope")}</p>
          <p>{t("accounts.routing.sticky")}</p>
          <p>{t("accounts.routing.delay")}</p>
        </div>
      </details>
      {editing && onSave ? (
        <PreferencesEditor account={account} busy={busy} onSave={onSave} onClose={() => setEditing(false)} />
      ) : null}
    </section>
  );
}

function PreferencesEditor({ account, busy, onSave, onClose }: PanelProps & { onSave: SavePreferences; onClose: () => void }) {
  const { t } = useTranslation();
  const [initial] = useState(() => ({
    date: account.subscriptionExpiresOn ?? "",
    primary: String(account.reservePrimaryPercent ?? 0),
    secondary: String(account.reserveSecondaryPercent ?? 0),
  }));
  const [draft, setDraft] = useState(initial);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);
  const changes: AccountUpdateRequest = {};
  if (draft.date !== initial.date) changes.subscriptionExpiresOn = draft.date || null;
  if (draft.primary !== initial.primary) changes.reservePrimaryPercent = Number(draft.primary);
  if (draft.secondary !== initial.secondary) changes.reserveSecondaryPercent = Number(draft.secondary);
  const dirty = Object.keys(changes).length > 0;
  const valid = [draft.primary, draft.secondary].every((value) => /^\d{1,3}$/.test(value))
    && AccountUpdateRequestSchema.safeParse(changes).success;
  const disabled = saving || busy;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (disabled || !dirty || !valid) return;
    setSaving(true);
    setFailed(false);
    try {
      await onSave(account.accountId, changes);
      onClose();
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !saving) onClose(); }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("accounts.routing.edit")}</DialogTitle>
          <DialogDescription>{t("accounts.routing.description")}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="min-w-0 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="subscription-end">{t("accounts.routing.expiry")}</Label>
            <div className="flex items-center gap-2">
              <Input
                id="subscription-end"
                type="date"
                max="9999-12-31"
                value={draft.date}
                disabled={disabled}
                onChange={(event) => setDraft({ ...draft, date: event.target.value })}
              />
              <Button
                type="button"
                variant="outline"
                disabled={disabled || !draft.date}
                onClick={() => setDraft({ ...draft, date: "" })}
              >
                {t("accounts.routing.clearDate")}
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">{t("accounts.routing.dateHelp")}</p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {windows(account).map(({ key, remaining }) => (
              <ReserveField
                key={key}
                name={key}
                value={draft[key]}
                remaining={remaining}
                disabled={disabled}
                onChange={(value) => setDraft({ ...draft, [key]: value })}
              />
            ))}
          </div>
          <p className="text-xs leading-5 text-muted-foreground">{t("accounts.routing.delay")}</p>
          {!valid || failed ? (
            <p role="alert" className="text-sm text-destructive">
              {t(failed ? "accounts.toasts.updateFailed" : "accounts.routing.invalid")}
            </p>
          ) : null}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={disabled || !valid || !dirty}>{t("common.actions.save")}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function ReserveField({ name, value, remaining, disabled, onChange }: {
  name: Window; value: string; remaining?: number | null; disabled: boolean; onChange: (value: string) => void;
}) {
  const { t } = useTranslation();
  const id = `reserve-${name}`;
  const percent = Number(value);
  const valid = /^\d{1,3}$/.test(value) && percent <= 100;
  const blocked = valid && percent > 0 && (remaining == null || remaining <= percent);
  return (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={id}>{t(`accounts.routing.${name}Field`)}</Label>
      <div className="relative">
        <Input
          id={id} type="number" inputMode="numeric" min={0} max={100} step={1} required
          className="pr-8" value={value} disabled={disabled} aria-invalid={!valid}
          aria-describedby={`${id}-hint`} onChange={(event) => onChange(event.target.value)}
        />
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-sm text-muted-foreground">%</span>
      </div>
      <p id={`${id}-hint`} className="text-xs text-muted-foreground">
        {valid && percent > 0
          ? t("accounts.routing.threshold", { used: 100 - percent })
          : t("accounts.routing.off")}
      </p>
      {blocked ? (
        <p className="flex items-start gap-1 text-xs text-amber-700 dark:text-amber-300">
          <CircleAlert className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
          {t(remaining == null ? "accounts.routing.missingWarning" : "accounts.routing.reachedWarning")}
        </p>
      ) : null}
    </div>
  );
}
