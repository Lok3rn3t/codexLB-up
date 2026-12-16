import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAuthStore } from "@/features/auth/hooks/use-auth";
import { ADMIN_PERMISSIONS, OPERATOR_PERMISSIONS } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";
import { UpdatePolicySchema, UpdateStatusSchema, type UpdateJob, type UpdateStatus } from "./api";
import { UpdatesGroup } from "./updates-group";

const url = "/api/runtime/updates";
const when = "2026-12-16T02:45:00Z";
const job: UpdateJob = {
  id: "job", action: "install", fromVersion: __APP_VERSION__, toVersion: "9.0.0", phase: "backing_up",
  status: "running", startedAt: when, finishedAt: null, message: null,
};
const status: UpdateStatus = {
  availability: "ready", currentVersion: __APP_VERSION__, deployment: "compose",
  latestVersion: "9.0.0", updateAvailable: true, checkedAt: when, storageBytes: 4096,
  releaseUrl: "https://github.com/Lok3rn3t/codexLB-up/releases/tag/v9.0.0",
  policy: { channel: "stable", autoUpdate: false, scheduleUtc: null,
    autoCleanup: true, keepVersions: 1, keepBackups: 3, backupDays: 7 },
  active: null, history: [],
  points: [
    { id: "safe", version: "1.1.1", sizeBytes: 700, canRollback: true, createdAt: when },
    { id: "expired", version: "1.0.0", sizeBytes: 500, canRollback: false, createdAt: when },
  ],
};
const button = (name: string) => screen.getByRole("button", { name });
const open = async () => {
  const view = renderWithProviders(<UpdatesGroup />);
  await screen.findByRole("button", { name: "Check for updates" });
  return view;
};

describe("Updates in Settings", () => {
  const previous = useAuthStore.getState().permissions;
  beforeEach(() => {
    useAuthStore.setState({ permissions: ADMIN_PERMISSIONS });
    window.history.replaceState({}, "", "/settings#updates");
    server.use(http.get(url, () => HttpResponse.json(status)));
  });
  afterEach(() => { act(() => { useAuthStore.setState({ permissions: previous }); }); });

  it("never loads a closed or unauthorized panel, and hides cached controls after losing access", async () => {
    const read = vi.fn();
    server.use(http.get(url, () => { read(); return HttpResponse.json(status); }));
    window.history.replaceState({}, "", "/settings");
    renderWithProviders(<UpdatesGroup />);
    expect(read).not.toHaveBeenCalled();
    await userEvent.click(button("Show updates"));
    await screen.findByRole("button", { name: "Install 9.0.0" });
    act(() => { useAuthStore.setState({ permissions: OPERATOR_PERMISSIONS }); });
    expect(screen.queryByText("Updates")).toBeNull();
    expect(screen.queryByText("Install 9.0.0")).toBeNull();
    expect(read).toHaveBeenCalledOnce();
  });

  it.each(["unconfigured", "authentication_required"] as const)("offers only public checks when %s", async (availability) => {
    const state = { ...status, availability, deployment: null };
    const check = vi.fn();
    server.use(http.get(url, () => HttpResponse.json(state)),
      http.post(url + "/check", async ({ request }) => {
        check(await request.json());
        return HttpResponse.json({ ...state, latestVersion: __APP_VERSION__, updateAvailable: false });
      }));
    await open();
    expect(screen.getByRole("link", { name: "Setup guide" })).toHaveAttribute("href", "https://lok3rn3t.github.io/codexLB-up/updates/");
    expect(screen.getByRole("link", { name: "Release notes" })).toHaveAttribute("href", status.releaseUrl);
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.queryByRole("button", { name: /Install |Roll back|Clean up/ })).toBeNull();
    await userEvent.click(button("Check for updates"));
    await screen.findByText("Up to date");
    expect(check).toHaveBeenCalledWith({});
  });

  it("requires confirmation to enable a UTC beta schedule and sends only validated policy fields", async () => {
    const saved = vi.fn();
    server.use(http.put(url + "/policy", async ({ request }) => {
      const policy = await request.json();
      saved(policy);
      return HttpResponse.json({ ...status, policy });
    }));
    await open();
    const versions = screen.getByRole("spinbutton", { name: "Previous versions" });
    fireEvent.change(versions, { target: { value: "11" } });
    expect(button("Save policy")).toBeDisabled();
    fireEvent.change(versions, { target: { value: "0" } });
    expect(screen.getByText(/zero previous versions/)).toBeVisible();
    expect(button("Install 9.0.0")).toBeDisabled();
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Release channel" }), "beta");
    await userEvent.click(screen.getByRole("switch", { name: "Install updates automatically" }));
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Install updates" }), "daily");
    fireEvent.change(screen.getByLabelText("Time (UTC)"), { target: { value: "03:45" } });
    await userEvent.click(button("Save policy"));
    expect(saved).not.toHaveBeenCalled();
    expect(screen.getByRole("alertdialog")).toHaveTextContent("Beta · Daily at 03:45 UTC");
    await userEvent.click(button("Enable automatic updates"));
    await waitFor(() => expect(saved).toHaveBeenCalledWith({ ...status.policy,
      autoUpdate: true, scheduleUtc: "03:45", channel: "beta", keepVersions: 0 }));
    await waitFor(() => expect(screen.queryByText("Save policy")).toBeNull());
  });

  it("never sends a stale or cancelled selection", async () => {
    const install = vi.fn();
    server.use(http.post(url + "/install", () => { install(); return HttpResponse.json(status); }));
    const { queryClient } = await open();
    await userEvent.click(button("Install 9.0.0"));
    await userEvent.click(button("Cancel"));
    await userEvent.click(button("Install 9.0.0"));
    server.use(http.get(url, () => HttpResponse.json({ ...status, latestVersion: "9.0.1" })));
    await act(() => queryClient.invalidateQueries());
    await screen.findByText(/deployment changed/);
    expect(button("Install")).toBeDisabled();
    expect(install).not.toHaveBeenCalled();
  });

  it("sends the exact confirmed version, blocks duplicate actions and polls until the new server responds", async () => {
    const install = vi.fn();
    server.use(http.post(url + "/install", async ({ request }) => {
      install(await request.json());
      return HttpResponse.json({ ...status, active: job });
    }));
    await open();
    await userEvent.click(button("Install 9.0.0"));
    await userEvent.click(button("Install"));
    await screen.findByText("Backing up data");
    expect(install).toHaveBeenCalledWith({ version: "9.0.0" });
    expect(button("Install 9.0.0")).toBeDisabled();
    expect(button("Clean up")).toBeDisabled();
    server.use(http.get(url, () => HttpResponse.json({
      ...status, currentVersion: "9.0.0", updateAvailable: false,
      history: [{ ...job, status: "succeeded", phase: "complete", finishedAt: when, cleanupIncomplete: true }],
    })));
    await screen.findByRole("button", { name: "Reload dashboard" }, { timeout: 6000 });
    expect(screen.getByText("Completed")).toBeVisible();
    expect(screen.getByText(/Cleanup was incomplete/)).toBeVisible();
    expect(install).toHaveBeenCalledOnce();
  });

  it("requires a separate data loss acknowledgement and excludes backup-only points", async () => {
    const restore = vi.fn();
    server.use(http.post(url + "/rollback", async ({ request }) => {
      restore(await request.json());
      return HttpResponse.json(status);
    }));
    await open();
    expect(screen.queryByRole("button", { name: "Roll back to 1.0.0" })).toBeNull();
    await userEvent.click(button("Roll back to 1.1.1"));
    const dialog = within(screen.getByRole("alertdialog"));
    expect(dialog.getByText(/After a successful rollback, automatic updates are turned off/)).toBeVisible();
    expect(dialog.getByRole("button", { name: "Roll back" })).toBeDisabled();
    await userEvent.click(dialog.getByRole("checkbox", { name: /may be lost/ }));
    await userEvent.click(dialog.getByRole("button", { name: "Roll back" }));
    await waitFor(() => expect(restore).toHaveBeenCalledWith({ pointId: "safe", confirmDataLoss: true }));
  });

  it("confirms scoped cleanup, rechecks status on conflict and never exposes server diagnostics", async () => {
    const cleanup = vi.fn();
    server.use(http.post(url + "/cleanup", async ({ request }) => {
      cleanup(await request.json());
      return HttpResponse.json({ error: { code: "busy", message: "host command diagnostics" } }, { status: 409 });
    }));
    await open();
    await userEvent.click(button("Clean up"));
    expect(cleanup).not.toHaveBeenCalled();
    await userEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Clean up" }));
    await screen.findByText(/deployment changed/);
    expect(cleanup).toHaveBeenCalledWith({ confirm: true });
    expect(screen.queryByText(/host command/)).toBeNull();
  });

  it.each(["unavailable", "recovery_required"] as const)("does not offer actions when %s", async (availability) => {
    server.use(http.get(url, () => HttpResponse.json({ ...status, availability })));
    renderWithProviders(<UpdatesGroup />);
    await screen.findByRole("link", { name: "Setup guide" });
    expect(screen.queryByRole("button", { name: /Install |Clean up|Roll back|Check for/ })).toBeNull();
  });

  it("locks a disconnected panel and rechecks status without replaying a write", async () => {
    const { queryClient } = await open();
    server.use(http.get(url, () => HttpResponse.error()));
    await act(() => queryClient.invalidateQueries());
    await screen.findByText(/Connection lost/);
    expect(button("Install 9.0.0")).toBeDisabled();
    server.use(http.get(url, () => HttpResponse.json(status)));
    await userEvent.click(button("Retry"));
    await waitFor(() => expect(button("Install 9.0.0")).toBeEnabled());
  });

  it("rejects foreign release links, invalid UTC times, fractions and unsafe retention limits", () => {
    for (const releaseUrl of ["javascript:alert(1)", "https://github.com/other/project/releases/latest"]) {
      expect(UpdateStatusSchema.safeParse({ ...status, releaseUrl }).success).toBe(false);
    }
    for (const invalid of [{ scheduleUtc: "24:00" }, { keepVersions: 1.5 }, { keepBackups: 0 }, { backupDays: 366 }]) {
      expect(UpdatePolicySchema.safeParse({ ...status.policy, ...invalid }).success).toBe(false);
    }
  });
});
