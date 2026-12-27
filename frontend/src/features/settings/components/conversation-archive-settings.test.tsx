import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { usePermission } from "@/features/auth/hooks/use-auth";
import { previewArchiveRetention } from "@/features/conversation-archive/api";
import { ConversationArchiveSettings } from "@/features/settings/components/conversation-archive-settings";
import { buildSettingsUpdateRequest } from "@/features/settings/payload";
import type { DashboardSettings } from "@/features/settings/schemas";
import { createDashboardSettings } from "@/test/mocks/factories";

vi.mock("@/features/conversation-archive/api", () => ({ previewArchiveRetention: vi.fn() }));
vi.mock("@/features/auth/hooks/use-auth", () => ({ usePermission: vi.fn(() => true) }));

const DEFAULT_PROVENANCE = {
  conversation_archive_enabled: { source: "default" as const, envValue: false, default: false },
};

function renderSettings(settings: DashboardSettings) {
  const onSave = vi.fn().mockResolvedValue(undefined);
  render(<ConversationArchiveSettings settings={settings} busy={false} onSave={onSave} />);
  return onSave;
}

describe("ConversationArchiveSettings", () => {
  it("renders the switch off with its inheritance badge and the read-only per-replica directory", () => {
    renderSettings(
      createDashboardSettings({
        conversationArchiveEnabled: false,
        conversationArchiveDir: "/srv/codex-lb/conversation-archive",
        provenance: DEFAULT_PROVENANCE,
      }),
    );

    expect(screen.getByText("Conversation archive")).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Archive upstream conversations" })).not.toBeChecked();
    expect(screen.getByText("Default (off)")).toBeInTheDocument();
    expect(screen.getByText("/srv/codex-lb/conversation-archive")).toBeInTheDocument();
    expect(screen.getByText(/per-replica local shard/i)).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("cannot enable the archive without confirming the dialog", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings({ conversationArchiveEnabled: false, provenance: DEFAULT_PROVENANCE });
    const onSave = renderSettings(settings);

    await user.click(screen.getByRole("switch", { name: "Archive upstream conversations" }));

    // Nothing is saved until the operator confirms; the dialog spells out the consequence.
    expect(onSave).not.toHaveBeenCalled();
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("All prompt/response bodies will be written to each replica's local archive directory");

    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onSave).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Archive upstream conversations" })).not.toBeChecked();
  });

  it("stores the dashboard value true only through the dialog's confirm action", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings({ conversationArchiveEnabled: false, provenance: DEFAULT_PROVENANCE });
    const onSave = renderSettings(settings);

    await user.click(screen.getByRole("switch", { name: "Archive upstream conversations" }));
    await user.click(await screen.findByRole("button", { name: "Enable recording" }));

    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave).toHaveBeenCalledWith(
      buildSettingsUpdateRequest(settings, { conversationArchiveEnabled: true }),
    );
  });

  it("turns the archive off immediately and shows the recording notice while it is on", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings({
      conversationArchiveEnabled: true,
      provenance: {
        conversation_archive_enabled: { source: "dashboard" as const, envValue: false, default: false },
      },
    });
    const onSave = renderSettings(settings);

    expect(screen.getByRole("status")).toHaveTextContent("Recording is on");

    await user.click(screen.getByRole("switch", { name: "Archive upstream conversations" }));

    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(onSave).toHaveBeenCalledWith(
      buildSettingsUpdateRequest(settings, { conversationArchiveEnabled: false }),
    );
  });

  it("blocks reset to inherited when the environment alias would start recording", () => {
    renderSettings(
      createDashboardSettings({
        conversationArchiveEnabled: false,
        provenance: {
          conversation_archive_enabled: { source: "dashboard" as const, envValue: true, default: false },
        },
      }),
    );

    expect(screen.getByRole("button", { name: "Reset to inherited" })).toBeDisabled();
    expect(screen.getByText(/Resetting would enable recording/)).toBeInTheDocument();
  });

  it("resets a dashboard-owned off value to inherited with an explicit null when inheriting keeps it off", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings({
      conversationArchiveEnabled: true,
      provenance: {
        conversation_archive_enabled: { source: "dashboard" as const, envValue: false, default: false },
      },
    });
    const onSave = renderSettings(settings);

    await user.click(screen.getByRole("button", { name: "Reset to inherited" }));

    const payload = buildSettingsUpdateRequest(settings, { conversationArchiveEnabled: null });
    expect(payload.conversationArchiveEnabled).toBeNull();
    expect(onSave).toHaveBeenCalledWith(payload);
  });

  it("does not send the toggle when an unrelated setting is saved", () => {
    const settings = createDashboardSettings({ provenance: DEFAULT_PROVENANCE });
    const payload = buildSettingsUpdateRequest(settings, { warmupModel: "gpt-5.6-sol" });
    expect("conversationArchiveEnabled" in payload).toBe(false);
    expect("conversationArchiveRetentionDays" in payload).toBe(false);
    expect("conversationArchiveMaxMib" in payload).toBe(false);
  });
});

const preview = { totalFiles: 10, totalBytes: 4096, removedFiles: 3, removedBytes: 1024, errors: 0 };
const defaults = { conversationArchiveRetentionDays: 14, conversationArchiveMaxMib: 0 };

describe("Archive cleanup", () => {
  it("hides cleanup from operators without access to conversations", () => {
    vi.mocked(usePermission).mockReturnValue(false);
    try {
      renderSettings(createDashboardSettings(defaults));
      expect(usePermission).toHaveBeenCalledWith("conversations:read");
      expect(screen.queryByText("Automatic cleanup")).not.toBeInTheDocument();
    } finally {
      vi.mocked(usePermission).mockReset();
    }
  });

  it("does not offer cleanup on an older backend", () => {
    renderSettings(createDashboardSettings({ conversationArchiveRetentionDays: undefined, conversationArchiveMaxMib: undefined }));
    expect(screen.queryByText("Automatic cleanup")).not.toBeInTheDocument();
  });

  it("previews the two-week policy without saving or enabling recording", async () => {
    const user = userEvent.setup();
    const onSave = renderSettings(createDashboardSettings(defaults));
    vi.mocked(previewArchiveRetention).mockResolvedValueOnce(preview);
    expect(screen.getByLabelText("Keep for (days)")).toHaveValue("14");
    await user.click(screen.getByRole("button", { name: "Preview cleanup" }));
    expect(previewArchiveRetention).toHaveBeenCalledWith(14, 0);
    expect(await screen.findByRole("status")).toHaveTextContent("3 of 10 files");
    expect(onSave).not.toHaveBeenCalled();
  });

  it("shows the archive size while cleanup is off without changing either limit", async () => {
    const user = userEvent.setup();
    const onSave = renderSettings(createDashboardSettings({ ...defaults, conversationArchiveRetentionDays: 0 }));
    vi.mocked(previewArchiveRetention).mockResolvedValueOnce({ ...preview, removedFiles: 0, removedBytes: 0 });
    expect(screen.getByText(/Automatic cleanup is off/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Preview cleanup" }));
    expect(previewArchiveRetention).toHaveBeenCalledWith(0, 0);
    expect(await screen.findByRole("status")).toHaveTextContent("0 of 10 files (0 B of 4.0 KiB)");
    expect(onSave).not.toHaveBeenCalled();
  });

  it("validates limits and saves only confirmed edits", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings(defaults);
    const onSave = renderSettings(settings);
    const input = screen.getByLabelText("Size limit per replica (MiB)");
    await user.clear(input);
    await user.type(input, "-4");
    expect(screen.getByRole("alert")).toHaveTextContent("whole numbers");
    expect(screen.getByRole("button", { name: "Review changes" })).toBeDisabled();
    await user.clear(input);
    await user.type(input, "1024");
    vi.mocked(previewArchiveRetention).mockResolvedValueOnce(preview).mockResolvedValueOnce(preview);
    await user.click(screen.getByRole("button", { name: "Review changes" }));
    expect(await screen.findByRole("alertdialog")).toHaveTextContent("Deletion is permanent");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onSave).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Review changes" }));
    await user.click(await screen.findByRole("button", { name: "Apply limits" }));
    expect(onSave).toHaveBeenCalledOnce();
    expect(onSave).toHaveBeenCalledWith(buildSettingsUpdateRequest(settings, { conversationArchiveMaxMib: 1024 }));
  });

  it("can turn both limits off even if preview is unavailable", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings(defaults);
    const onSave = renderSettings(settings);
    vi.mocked(previewArchiveRetention).mockRejectedValueOnce(new Error("unavailable"));
    await user.click(screen.getByRole("button", { name: "Preview cleanup" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not check");
    const age = screen.getByLabelText("Keep for (days)");
    await user.clear(age);
    await user.type(age, "0");
    await user.click(screen.getByRole("button", { name: "Disable cleanup" }));
    expect(onSave).toHaveBeenCalledWith(buildSettingsUpdateRequest(settings, { conversationArchiveRetentionDays: 0 }));
  });

  it("stages reset to the default and requires confirmation before re-enabling age cleanup", async () => {
    const user = userEvent.setup();
    const settings = createDashboardSettings({
      ...defaults, conversationArchiveRetentionDays: 0,
      provenance: { conversation_archive_retention_days: { source: "dashboard", envValue: null, default: 14 } },
    });
    const onSave = renderSettings(settings);
    await user.click(screen.getByRole("button", { name: "Reset to inherited" }));
    expect(screen.getByLabelText("Keep for (days)")).toHaveValue("14");
    expect(onSave).not.toHaveBeenCalled();
    vi.mocked(previewArchiveRetention).mockResolvedValueOnce(preview);
    await user.click(screen.getByRole("button", { name: "Review changes" }));
    await user.click(await screen.findByRole("button", { name: "Apply limits" }));
    expect(onSave).toHaveBeenCalledWith(buildSettingsUpdateRequest(settings, { conversationArchiveRetentionDays: null }));
  });
});
