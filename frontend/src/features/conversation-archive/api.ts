import { z } from "zod";

import { get } from "@/lib/api-client";

import { ConversationArchiveRecordsResponseSchema } from "@/features/conversation-archive/schemas";

const CONVERSATION_ARCHIVE_PATH = "/api/conversation-archive";

const ArchivePreviewSchema = z.object({
  totalFiles: z.number().int().nonnegative(),
  totalBytes: z.number().int().nonnegative(),
  removedFiles: z.number().int().nonnegative(),
  removedBytes: z.number().int().nonnegative(),
  errors: z.number().int().nonnegative(),
});

export function previewArchiveRetention(days: number, maxMib: number) {
  return get(`${CONVERSATION_ARCHIVE_PATH}/retention-preview?days=${days}&maxMib=${maxMib}`, ArchivePreviewSchema);
}

export type ConversationArchiveRecordParams = {
  file?: string;
  limit?: number;
  offset?: number;
  direction?: string;
  kind?: string;
  transport?: string;
  requestId?: string;
  requestedAt?: string;
};

export function listConversationArchiveRecords(params: ConversationArchiveRecordParams) {
  const query = new URLSearchParams();
  if (params.file) {
    query.set("file", params.file);
  }
  if (typeof params.limit === "number") {
    query.set("limit", String(params.limit));
  }
  if (typeof params.offset === "number") {
    query.set("offset", String(params.offset));
  }
  if (params.direction) {
    query.set("direction", params.direction);
  }
  if (params.kind) {
    query.set("kind", params.kind);
  }
  if (params.transport) {
    query.set("transport", params.transport);
  }
  if (params.requestId) {
    query.set("requestId", params.requestId);
  }
  if (params.requestedAt) {
    query.set("requestedAt", params.requestedAt);
  }
  return get(`${CONVERSATION_ARCHIVE_PATH}/records?${query.toString()}`, ConversationArchiveRecordsResponseSchema);
}
