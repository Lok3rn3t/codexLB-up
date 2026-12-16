import { z } from "zod";

import { get, post, put } from "@/lib/api-client";

export const UpdatePolicySchema = z.object({
  channel: z.enum(["stable", "beta"]),
  autoUpdate: z.boolean(),
  scheduleUtc: z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/).nullable(),
  autoCleanup: z.boolean(),
  keepVersions: z.int().min(0).max(10),
  keepBackups: z.int().min(1).max(100),
  backupDays: z.int().min(1).max(365),
});

const timestamp = z.iso.datetime({ offset: true });
const job = z.object({
  id: z.string().min(1),
  action: z.enum(["install", "rollback", "cleanup"]),
  fromVersion: z.string(),
  toVersion: z.string().nullable(),
  phase: z.enum([
    "checking", "preparing", "draining", "backing_up", "installing", "verifying",
    "restoring", "recovering", "cleaning", "complete", "failed", "recovery_required",
  ]),
  status: z.enum(["running", "succeeded", "failed", "recovered", "recovery_required"]),
  startedAt: timestamp,
  finishedAt: timestamp.nullable(),
  cleanupIncomplete: z.boolean().optional(),
  message: z.string().nullable(),
});

const point = z.object({
  id: z.string().min(1),
  version: z.string(),
  createdAt: timestamp,
  sizeBytes: z.int().nonnegative(),
  canRollback: z.boolean(),
});

export const UpdateStatusSchema = z.object({
  currentVersion: z.string().min(1),
  latestVersion: z.string().min(1).nullable(),
  updateAvailable: z.boolean(),
  releaseUrl: z.string().regex(/^https:\/\/github\.com\/Lok3rn3t\/codexLB-up\/releases(?:\/latest|\/tag\/[A-Za-z0-9._-]+)?\/?$/i),
  checkedAt: timestamp.nullable(),
  availability: z.enum(["unconfigured", "unavailable", "ready", "recovery_required", "authentication_required"]),
  deployment: z.enum(["compose", "docker", "portainer", "python", "uv", "helm"]).nullable(),
  policy: UpdatePolicySchema,
  storageBytes: z.int().nonnegative(),
  active: job.nullable(),
  history: z.array(job),
  points: z.array(point),
});

export type UpdatePolicy = z.infer<typeof UpdatePolicySchema>;
export type UpdateStatus = z.infer<typeof UpdateStatusSchema>;
export type UpdateJob = z.infer<typeof job>;
export type RecoveryPoint = z.infer<typeof point>;
export type UpdateAction =
  | { kind: "check" }
  | { kind: "policy"; policy: UpdatePolicy }
  | { kind: "install"; version: string }
  | { kind: "rollback"; point: RecoveryPoint }
  | { kind: "cleanup" };

const url = "/api/runtime/updates";

export function getUpdateStatus(signal: AbortSignal) {
  return get(url, UpdateStatusSchema, { signal, cache: "no-store" });
}

export function runUpdateAction(action: UpdateAction) {
  switch (action.kind) {
    case "check":
      return post(url + "/check", UpdateStatusSchema, { body: {} });
    case "policy":
      return put(url + "/policy", UpdateStatusSchema, { body: UpdatePolicySchema.parse(action.policy) });
    case "install":
      return post(url + "/install", UpdateStatusSchema, { body: { version: action.version } });
    case "rollback":
      return post(url + "/rollback", UpdateStatusSchema, { body: { pointId: action.point.id, confirmDataLoss: true } });
    case "cleanup":
      return post(url + "/cleanup", UpdateStatusSchema, { body: { confirm: true } });
  }
}
