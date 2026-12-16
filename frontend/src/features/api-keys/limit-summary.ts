import type { useTranslation } from "react-i18next";

import type { LimitRule, LimitType } from "@/features/api-keys/schemas";
import { formatCompactNumber } from "@/utils/formatters";

const LIMIT_TYPE_SHORT: Record<LimitType, string> = {
  total_tokens: "Tokens",
  input_tokens: "Input",
  output_tokens: "Output",
  cost_usd: "Cost",
  credits: "Credits",
};

export function formatLimitSummary(limits: LimitRule[], t: ReturnType<typeof useTranslation>["t"]): string {
  if (limits.length === 0) return "-";
  return limits
    .map((l) => {
      const type = t(`apiKeys.limitTypes.${l.limitType}`, { defaultValue: LIMIT_TYPE_SHORT[l.limitType] });
      const isCost = l.limitType === "cost_usd";
      const current = isCost
        ? `$${(l.currentValue / 1_000_000).toFixed(2)}`
        : l.currentCredits ?? formatCompactNumber(l.currentValue);
      const max = isCost
        ? `$${(l.maxValue / 1_000_000).toFixed(2)}`
        : formatCompactNumber(l.maxValue);
      return `${type}: ${current}/${max} ${l.limitWindow}`;
    })
    .join(" | ");
}
