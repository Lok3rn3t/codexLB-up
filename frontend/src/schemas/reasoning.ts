export const REASONING_EFFORTS = ["minimal", "low", "medium", "high", "xhigh", "max", "ultra", "persistent"] as const;
export type ReasoningEffortType = (typeof REASONING_EFFORTS)[number];
