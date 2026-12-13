import type { TFunction } from "i18next";

import type { RequestUpstream } from "@/features/dashboard/schemas";

const POOL = "subscription_pool";

export function upstreamOptionsForLogs(entries: RequestUpstream[], t: TFunction) {
  const labels = entries.map(({ id, displayName, isDeleted }) => {
    if (id === POOL) return t("dashboard.filters.subscriptionPool");
    if (isDeleted) return t("dashboard.filters.removedSource", { id });
    return displayName?.trim() || id;
  });
  const counts = new Map<string, number>();
  for (const label of labels) counts.set(label, (counts.get(label) ?? 0) + 1);

  return entries.map(({ id }, index) => ({
    value: id,
    label: (counts.get(labels[index]) ?? 0) > 1 ? `${labels[index]} · ${id}` : labels[index],
  }));
}
