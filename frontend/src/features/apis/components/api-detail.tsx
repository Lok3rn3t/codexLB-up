import {
	Ellipsis,
	KeyRound,
	Pencil,
	Play,
	RefreshCw,
	RotateCcw,
	Trash2,
} from "lucide-react";
import { lazy, Suspense, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { AlertMessage } from "@/components/alert-message";
import { Button } from "@/components/ui/button";
import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Switch } from "@/components/ui/switch";
import type { ApiKey } from "@/features/api-keys/schemas";
import type { AccountCostDonutProps } from "@/features/apis/components/account-cost-donut";
import { ApiKeyInfo } from "@/features/apis/components/api-key-info";
import type { ApiTrendChartProps } from "@/features/apis/components/api-trend-chart";
import type { ApiKeyUsage7DayResponse } from "@/features/apis/schemas";

const AccountCostDonut = lazy(() =>
	import("@/features/apis/components/account-cost-donut").then((module) => ({
		default: (props: AccountCostDonutProps) => <module.AccountCostDonut {...props} />,
	})),
);
const ApiTrendChart = lazy(() =>
	import("@/features/apis/components/api-trend-chart").then((module) => ({
		default: (props: ApiTrendChartProps) => <module.ApiTrendChart {...props} />,
	})),
);

export type ApiDetailProps = {
	apiKey: ApiKey | null;
	observationDays?: number;
	onObservationDaysChange?: (days: number) => void;
	trends?: {
		cost: { t: string; v: number }[];
		tokens: { t: string; v: number }[];
	} | null;
	usage?: ApiKeyUsage7DayResponse | null;
	usageLoading?: boolean;
	usageError?: string | null;
	busy: boolean;
	/** Read-only sessions see the key without edit, regenerate, enable/disable or delete. */
	readOnly?: boolean;
	onEdit: (apiKey: ApiKey) => void;
	onDelete: (apiKey: ApiKey) => void;
	onRegenerate: (apiKey: ApiKey) => void;
	onReset?: (apiKey: ApiKey) => void;
	onToggleActive: (apiKey: ApiKey) => void;
};

function accumulateData(
	data: { t: string; v: number }[],
): { t: string; v: number }[] {
	let sum = 0;
	return data.map((point) => {
		sum += point.v;
		return { t: point.t, v: sum };
	});
}

export function ApiDetail({
	apiKey,
	observationDays = 7,
	onObservationDaysChange,
	trends,
	usage,
	usageLoading = false,
	usageError = null,
	busy,
	readOnly = false,
	onEdit,
	onDelete,
	onRegenerate,
	onReset,
	onToggleActive,
}: ApiDetailProps) {
	const { t } = useTranslation();
	const [showAccumulated, setShowAccumulated] = useState(false);

	const chartData = useMemo(() => {
		if (!trends) return null;
		if (!showAccumulated) return trends;
		return {
			cost: accumulateData(trends.cost),
			tokens: accumulateData(trends.tokens),
		};
	}, [trends, showAccumulated]);

	const usageSummary = useMemo(() => {
		if (!usage) return null;
		return {
			requestCount: usage.totalRequests,
			totalTokens: usage.totalTokens,
            tokenUsage: usage.tokenUsage,
			cachedInputTokens: usage.cachedInputTokens,
			totalCostUsd: usage.totalCostUsd,
		};
	}, [usage]);

	const usageMessage = useMemo(() => {
		if (usage) return null;
		if (usageLoading) return t("apis.detail.loadingUsage", { count: observationDays });
		if (usageError) return t("apis.detail.usageUnavailable");
		return null;
	}, [t, usage, usageError, usageLoading, observationDays]);

	const hasDonutData = usage && usage.accountCosts.length > 0;
	const hasTrends = trends && (trends.cost.length > 0 || trends.tokens.length > 0);

	if (!apiKey) {
		return (
			<div className="flex flex-col items-center justify-center rounded-xl border border-dashed p-12">
				<div className="flex h-12 w-12 items-center justify-center rounded-xl bg-muted">
					<KeyRound className="h-5 w-5 text-muted-foreground" />
				</div>
				<p className="mt-3 text-sm font-medium text-muted-foreground">
					{t("apis.detail.emptyTitle")}
				</p>
				<p className="mt-1 text-xs text-muted-foreground/70">
					{t("apis.detail.emptyDescription")}
				</p>
			</div>
		);
	}

	return (
		<div
			key={apiKey.id}
			className="animate-fade-in-up space-y-4 rounded-xl border bg-card p-5"
		>
			<div className="flex items-start justify-between">
				<h2 className="text-base font-semibold">{apiKey.name}</h2>
				{readOnly ? null : (
				<DropdownMenu>
					<DropdownMenuTrigger asChild>
						<Button
							type="button"
							size="icon-sm"
							variant="ghost"
							disabled={busy}
						>
							<Ellipsis className="size-4" />
							<span className="sr-only">{t("apiKeys.table.actions")}</span>
						</Button>
					</DropdownMenuTrigger>
					<DropdownMenuContent align="end">
						<DropdownMenuItem onClick={() => onEdit(apiKey)}>
							<Pencil className="size-4" />
							{t("common.actions.edit")}
						</DropdownMenuItem>
						<DropdownMenuItem onClick={() => onRegenerate(apiKey)}>
							<RefreshCw className="size-4" />
							{t("common.actions.regenerate")}
						</DropdownMenuItem>
					</DropdownMenuContent>
				</DropdownMenu>
				)}
			</div>

			{onObservationDaysChange ? (
				<label className="flex items-center gap-2 text-sm">
					{t("apis.observation.label")}
					<select
						className="rounded-md border bg-background px-2 py-1"
						value={observationDays}
						onChange={(event) => onObservationDaysChange(Number(event.target.value))}
					>
						{[7, 30, 60, 90].map((days) => (
							<option key={days} value={days}>{t("apis.observation.days", { count: days })}</option>
						))}
					</select>
				</label>
			) : null}

			{hasDonutData || hasTrends ? (
				<div
					className="rounded-xl border bg-card p-4 lg:flex lg:items-start"
					data-testid="api-usage-panel"
				>
					{hasDonutData && (
						<div className={hasTrends ? "lg:w-[25%] lg:shrink-0 lg:pr-4" : "lg:w-full"}>
							<Suspense fallback={<div className="h-[240px]" />}>
								<AccountCostDonut
									accountCosts={usage.accountCosts}
									totalCostUsd={usage.totalCostUsd}
									observationDays={observationDays}
								/>
							</Suspense>
						</div>
					)}
					{hasTrends ? (
						<div
							className={
								hasDonutData
									? "mt-4 border-t pt-4 lg:mt-0 lg:max-w-[75%] lg:flex-1 lg:border-t-0 lg:border-l lg:pl-4 lg:pt-0"
									: "lg:w-full"
							}
							data-testid="api-trend-panel"
						>
							<div className="mb-3 flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
								<div>
										<h3 className="text-sm font-semibold">{t("apis.detail.usageTrend")}</h3>
										<p className="text-xs text-muted-foreground">{t("apis.detail.usageTrendDescription", { count: observationDays })}</p>
								</div>
								<div className="flex flex-wrap items-center justify-start gap-3 md:justify-end">
									<div className="flex items-center gap-3 text-[10px] text-muted-foreground" data-testid="api-trend-legend">
										<span className="flex items-center gap-1.5">
												{t("apiKeys.limitTypes.total_tokens")}
											<span className="inline-block h-2 w-2 rounded-full bg-chart-2" />
										</span>
										<span className="flex items-center gap-1.5">
												{t("apiKeys.limitTypes.cost_usd")}
											<span className="inline-block h-2 w-2 rounded-full bg-chart-1" />
										</span>
									</div>
									<div className="flex items-center gap-1.5 rounded-md border px-2 py-1">
											<span id="api-trend-accumulated-label" className="text-[10px]">{t("apis.detail.accumulated")}</span>
										<Switch
											size="sm"
											aria-labelledby="api-trend-accumulated-label"
											checked={showAccumulated}
											onCheckedChange={setShowAccumulated}
										/>
									</div>
								</div>
							</div>
							{chartData ? (
								<Suspense fallback={<div className="h-[260px]" />}>
									<ApiTrendChart cost={chartData.cost} tokens={chartData.tokens} />
								</Suspense>
							) : null}
						</div>
					) : null}
				</div>
			) : null}

			{usageError ? (
				<AlertMessage variant="error">{usageError}</AlertMessage>
			) : null}

			<ApiKeyInfo
				apiKey={apiKey}
				usageSummary={usageSummary}
				usageMessage={usageMessage}
				allowUsageSummaryFallback={false}
			/>

			{readOnly ? null : (
			<div className="flex flex-wrap gap-2 border-t pt-4">
				{onReset && apiKey.limits.length > 0 ? (
					<Button
						type="button"
						size="sm"
						variant="outline"
						className="h-8 gap-1.5 text-xs"
						onClick={() => onReset(apiKey)}
						disabled={busy}
					>
						<RotateCcw className="size-3.5" aria-hidden="true" />
						{t("apiKeys.reset.action")}
					</Button>
				) : null}
				{apiKey.isActive ? (
					<Button
						type="button"
						size="sm"
						variant="outline"
						className="h-8 gap-1.5 text-xs"
						onClick={() => onToggleActive(apiKey)}
						disabled={busy}
					>
						<Ellipsis className="h-3.5 w-3.5" />
							{t("common.actions.disable")}
					</Button>
				) : (
					<Button
						type="button"
						size="sm"
						className="h-8 gap-1.5 text-xs"
						onClick={() => onToggleActive(apiKey)}
						disabled={busy}
					>
						<Play className="h-3.5 w-3.5" />
							{t("common.actions.enable")}
					</Button>
				)}
				<Button
					type="button"
					size="sm"
					variant="destructive"
					className="h-8 gap-1.5 text-xs"
					onClick={() => onDelete(apiKey)}
					disabled={busy}
				>
					<Trash2 className="h-3.5 w-3.5" />
					{t("common.actions.delete")}
				</Button>
			</div>
			)}
		</div>
	);
}
