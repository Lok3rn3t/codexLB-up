import { useMutation } from "@tanstack/react-query";
import { CircleAlert, CircleCheck, FlaskConical, LoaderCircle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { testAccountResponse } from "@/features/accounts/api";
import type {
  AccountDiagnosticRequest, AccountDiagnosticResponse, AccountSummary,
} from "@/features/accounts/schemas";
import { useModels } from "@/features/api-keys/hooks/use-models";
import { usePrivacyStore } from "@/hooks/use-privacy";
import { ApiError } from "@/lib/api-client";

type DiagnosticProps = {
  account: AccountSummary;
  disabled: boolean;
  speedPolicy?: { prohibitFastMode: boolean; prohibitUltrafastMode: boolean };
};

export function AccountDiagnostic(props: DiagnosticProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button type="button" size="sm" variant="outline" className="h-8 gap-1.5 text-xs" disabled={props.disabled}>
          <FlaskConical className="h-3.5 w-3.5" />
          {t("accounts.diagnostic.action")}
        </Button>
      </DialogTrigger>
      {open ? <TestDialog key={props.account.accountId} {...props} close={() => setOpen(false)} /> : null}
    </Dialog>
  );
}

type Speed = "standard" | NonNullable<AccountDiagnosticRequest["serviceTier"]>;

function TestDialog({ account, disabled, speedPolicy, close }: DiagnosticProps & { close: () => void }) {
  const { t } = useTranslation();
  const blurred = usePrivacyStore((s) => s.blurred);
  const [model, setModel] = useState("");
  const [speed, setSpeed] = useState<Speed>("standard");
  const catalog = useModels();
  const models = catalog.data?.filter((item) => !item.sourceOnly && !item.apiUnsupported) ?? [];
  const test = useMutation({
    mutationFn: (payload: AccountDiagnosticRequest) => testAccountResponse(account.accountId, payload),
    retry: false,
    networkMode: "always",
    gcTime: 0,
  });
  const blocked = (speed === "priority" && speedPolicy?.prohibitFastMode)
    || (speed === "ultrafast" && speedPolicy?.prohibitUltrafastMode);
  const canRun = !disabled && !test.isPending && !blocked && !catalog.isError && models.some((item) => item.id === model);
  const error = test.error instanceof ApiError ? test.error.code : null;
  const preventPendingDismiss = (event: Event | React.SyntheticEvent) => {
    if (test.isPending) event.preventDefault();
  };

  return (
    <DialogContent
      className="max-h-[92dvh] overflow-y-auto p-4 sm:max-w-md sm:p-6"
      showCloseButton={false}
      onEscapeKeyDown={preventPendingDismiss}
      onInteractOutside={preventPendingDismiss}
    >
      <DialogHeader>
        <DialogTitle>{t("accounts.diagnostic.title")}</DialogTitle>
        {!blurred ? (
          <p className="truncate text-sm font-medium">{account.alias || account.displayName || account.email}</p>
        ) : null}
        <DialogDescription>{t("accounts.diagnostic.warning")}</DialogDescription>
      </DialogHeader>

      <div className="grid min-w-0 gap-3 text-sm">
        <div className="grid min-w-0 gap-1.5">
          <span className="font-medium">{t("dashboard.filters.model")}</span>
          <Select
            value={model}
            disabled={test.isPending || catalog.isError || !models.length}
            onValueChange={(id) => { test.reset(); setModel(id); }}
          >
            <SelectTrigger aria-label={t("dashboard.filters.model")} className="w-full min-w-0">
              <SelectValue placeholder={catalog.isPending ? t("common.loading") : t("accounts.diagnostic.choose")} />
            </SelectTrigger>
            <SelectContent position="popper" className="max-w-[calc(100vw-4rem)]">
              {models.map((item) => <SelectItem key={item.id} value={item.id}>{item.id}</SelectItem>)}
            </SelectContent>
          </Select>
          {catalog.isError ? <p role="alert">{t("accounts.diagnostic.modelsError")}</p> : null}
          {catalog.isSuccess && !models.length ? <p role="alert">{t("accounts.diagnostic.empty")}</p> : null}
        </div>
        <fieldset disabled={test.isPending} className="grid min-w-0 gap-1.5">
          <legend className="mb-1.5 font-medium">{t("accounts.diagnostic.speed")}</legend>
          <div className="grid grid-cols-3 gap-1.5">
            {(["standard", "priority", "ultrafast"] as const).map((tier) => (
              <Button
                key={tier}
                type="button"
                variant={tier === speed ? "default" : "outline"}
                size="sm"
                aria-pressed={tier === speed}
                className="min-w-0 px-1 text-xs sm:text-sm"
                disabled={(tier === "priority" && speedPolicy?.prohibitFastMode)
                  || (tier === "ultrafast" && speedPolicy?.prohibitUltrafastMode)}
                onClick={() => { test.reset(); setSpeed(tier); }}
              >
                {t(`accounts.diagnostic.${tier === "priority" ? "fast" : tier}`)}
              </Button>
            ))}
          </div>
        </fieldset>
      </div>

      {test.isError || blocked ? (
        <p role="alert" className="text-sm text-destructive">
          {blocked || error === "account_diagnostic_blocked"
            ? t("accounts.diagnostic.blocked")
            : error === "account_diagnostic_refresh_failed"
              ? t("accounts.diagnostic.authError")
              : t("accounts.diagnostic.requestError")}
        </p>
      ) : null}
      {test.data ? <TestResult result={test.data} /> : null}

      <DialogFooter className="flex-row justify-end">
        <Button type="button" variant="outline" disabled={test.isPending} onClick={close}>
          {t("common.actions.close")}
        </Button>
        <Button
          type="button"
          disabled={!canRun}
          onClick={() => test.mutate({
            model, confirmUsage: true, ...(speed === "standard" ? {} : { serviceTier: speed }),
          })}
        >
          {test.isPending ? <LoaderCircle className="size-4 animate-spin" /> : null}
          {test.isPending ? t("accounts.diagnostic.running") : t("accounts.diagnostic.run")}
        </Button>
      </DialogFooter>
    </DialogContent>
  );
}

function TestResult({ result }: { result: AccountDiagnosticResponse }) {
  const { t } = useTranslation();
  const duration = (ms: number | null) => ms === null ? "—" : `${ms} ms`;
  const tier = (value: string) => value === "priority" ? t("accounts.diagnostic.priority") : value;
  const differs = result.requestedServiceTier && result.actualServiceTier
    && result.requestedServiceTier !== result.actualServiceTier;
  const rows = [
    [t("accounts.diagnostic.requested"), result.requestedServiceTier
      ? tier(result.requestedServiceTier) : t("accounts.diagnostic.standard")],
    [t("accounts.diagnostic.reported"), result.actualServiceTier
      ? tier(result.actualServiceTier) : t("accounts.diagnostic.unconfirmed")],
    [t("dashboard.requestDetails.firstUpstream"), duration(result.firstEventMs)],
    [t("dashboard.requestDetails.created"), duration(result.responseCreatedMs)],
    [t("dashboard.requestDetails.elapsed"), duration(result.elapsedMs)],
  ];

  return (
    <div role="status" className="grid gap-3 rounded-lg border bg-muted/25 p-3 text-sm">
      <div className="flex items-center gap-2 font-medium">
        {result.outcome === "completed"
          ? <CircleCheck className="size-4 shrink-0 text-emerald-600" />
          : <CircleAlert className="size-4 shrink-0 text-destructive" />}
        {t(`accounts.diagnostic.${result.outcome}`)}
        {result.httpStatus !== null ? (
          <span className="ml-auto shrink-0 rounded border bg-background px-1.5 py-0.5 font-mono text-xs">
            HTTP {result.httpStatus}
          </span>
        ) : null}
      </div>
      {differs ? (
        <p className="text-xs font-medium text-amber-800 dark:text-amber-300">{t("dashboard.filters.differentTier")}</p>
      ) : null}
      <dl className="grid gap-1.5 text-xs">
        {rows.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-2">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-medium tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
