import { summarizeTokenUsage } from "@/utils/token-usage";
import type { TokenUsageCoverage } from "@/schemas/token-usage";
import { Ellipsis, KeyRound, Pencil, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { EmptyState } from "@/components/empty-state";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatLimitSummary } from "@/features/api-keys/limit-summary";
import type { ApiKey } from "@/features/api-keys/schemas";
import { useDateDisplayFormatStore, type DateDisplayFormat } from "@/hooks/use-date-format";
import { formatCompactNumber, formatCurrency, formatTimeLong } from "@/utils/formatters";

function formatExpiry(value: string | null, neverLabel: string, displayFormat: DateDisplayFormat): string {
  if (!value) {
    return neverLabel;
  }
  const parsed = formatTimeLong(value, displayFormat);
  return `${parsed.date} ${parsed.time}`;
}

function formatUsageSummary(
  requestCount: number,
  totalTokens: number,
  cachedInputTokens: number,
  totalCostUsd: number,
  t: ReturnType<typeof useTranslation>["t"],
  coverage?: TokenUsageCoverage,
): string {
  const measured = summarizeTokenUsage(totalTokens, coverage);
  const total = measured.value;
  const cached = formatCompactNumber(cachedInputTokens);
  const requests = formatCompactNumber(requestCount);
  const cost = formatCurrency(totalCostUsd);
  return `${t("apiKeys.table.usageSummary", { total, cached, requests, cost })} · ${measured.note}`;
}

function getUsageValue(apiKey: ApiKey, t: ReturnType<typeof useTranslation>["t"]): string {
  if (!apiKey.usageSummary) {
    return t("apiKeys.table.noUsage");
  }

  return formatUsageSummary(
    apiKey.usageSummary.requestCount,
    apiKey.usageSummary.totalTokens,
    apiKey.usageSummary.cachedInputTokens,
    apiKey.usageSummary.totalCostUsd,
    t,
    apiKey.usageSummary.tokenUsage,
  );
}

function getLimitValue(apiKey: ApiKey, t: ReturnType<typeof useTranslation>["t"]): string {
  if (apiKey.limits.length === 0) {
    return t("apiKeys.table.noLimit");
  }

  return formatLimitSummary(apiKey.limits, t);
}

export type ApiKeyTableProps = {
  keys: ApiKey[];
  busy: boolean;
  onEdit: (apiKey: ApiKey) => void;
  onDelete: (apiKey: ApiKey) => void;
  onRegenerate: (apiKey: ApiKey) => void;
  onReset?: (apiKey: ApiKey) => void;
};

export function ApiKeyTable({ keys, busy, onEdit, onDelete, onRegenerate, onReset }: ApiKeyTableProps) {
  const { t } = useTranslation();
  const dateDisplayFormat = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  if (keys.length === 0) {
    return <EmptyState icon={KeyRound} title={t("apiKeys.table.empty")} />;
  }

  return (
    <div className="overflow-x-auto rounded-xl border">
    <Table className="table-fixed">
      <TableHeader>
        <TableRow>
          <TableHead className="w-[20%] min-w-[12rem] pl-4 text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.name")}</TableHead>
          <TableHead className="w-[10%] min-w-[8rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.prefix")}</TableHead>
          <TableHead className="w-[9%] min-w-[6.5rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.models")}</TableHead>
          <TableHead className="w-[9%] min-w-[6.5rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.traffic")}</TableHead>
          <TableHead className="w-[26%] min-w-[17rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.usage")}</TableHead>
          <TableHead className="w-[14%] min-w-[12rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.limit")}</TableHead>
          <TableHead className="w-[8%] min-w-[7rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.expiry")}</TableHead>
          <TableHead className="w-[7%] min-w-[5.5rem] text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.status")}</TableHead>
          <TableHead className="w-[6%] min-w-[4.5rem] pr-4 text-right text-[11px] uppercase tracking-wider text-muted-foreground/80">{t("apiKeys.table.actions")}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {keys.map((apiKey) => {
          const models = apiKey.allowedModels?.join(", ") || t("common.options.all");
          const trafficClass = apiKey.trafficClass === "opportunistic" ? t("common.traffic.opportunistic") : t("common.traffic.foreground");

          return (
            <TableRow key={apiKey.id}>
              <TableCell className="pl-4 font-medium truncate">{apiKey.name}</TableCell>
              <TableCell className="truncate font-mono text-xs">{apiKey.keyPrefix}</TableCell>
              <TableCell className="truncate">{models}</TableCell>
              <TableCell className="truncate text-xs tabular-nums">{trafficClass}</TableCell>
              <TableCell className="text-xs tabular-nums leading-tight whitespace-normal">{getUsageValue(apiKey, t)}</TableCell>
              <TableCell className="text-xs tabular-nums leading-tight whitespace-normal">{getLimitValue(apiKey, t)}</TableCell>
              <TableCell className="truncate text-xs text-muted-foreground">{formatExpiry(apiKey.expiresAt, t("common.time.never"), dateDisplayFormat)}</TableCell>
              <TableCell>
                <Badge className={apiKey.isActive ? "bg-emerald-500 text-white" : "bg-zinc-500 text-white"}>
                  {apiKey.isActive ? t("common.states.active") : t("common.states.disabled")}
                </Badge>
              </TableCell>
              <TableCell className="pr-4 text-right">
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button type="button" size="icon-sm" variant="ghost" disabled={busy}>
                      <Ellipsis className="size-4" />
                      <span className="sr-only">{t("apiKeys.table.actions")}</span>
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem onClick={() => onEdit(apiKey)}>
                      <Pencil className="size-4" />
                      {t("common.actions.edit")}
                    </DropdownMenuItem>
                    {onReset && apiKey.limits.length > 0 ? (
                      <DropdownMenuItem onClick={() => onReset(apiKey)}>
                        <RotateCcw className="size-4" />
                        {t("apiKeys.reset.action")}
                      </DropdownMenuItem>
                    ) : null}
                    <DropdownMenuItem onClick={() => onRegenerate(apiKey)}>
                      <RefreshCw className="size-4" />
                      {t("common.actions.regenerate")}
                    </DropdownMenuItem>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem variant="destructive" onClick={() => onDelete(apiKey)}>
                      <Trash2 className="size-4" />
                      {t("common.actions.delete")}
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
    </div>
  );
}
