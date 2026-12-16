import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { ApiKeysSection } from "./api-keys-section";
import { createApiKey } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";

function section(disabled = false) {
  return (
    <ApiKeysSection
      apiKeyAuthEnabled
      hideUpstreamQuotaFromApiKeys={false}
      disabled={disabled}
      onApiKeyAuthEnabledChange={vi.fn()}
      onHideUpstreamQuotaFromApiKeysChange={vi.fn()}
    />
  );
}

function renderSection(disabled = false) {
  return renderWithProviders(section(disabled));
}

describe("API key usage reset", () => {
  it("rechecks a changed inventory and never adds newly eligible keys", async () => {
    const user = userEvent.setup();
    const first = createApiKey({ id: "first", name: "Alpha" });
    const second = createApiKey({ id: "second", name: "Bravo" });
    const third = createApiKey({ id: "third", name: "Charlie" });
    const other = createApiKey({ id: "other", name: "Other" });
    let keys = [first, second, third, { ...other, limits: [] }];
    const updates: string[] = [];
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json(keys)),
      http.patch("/api/api-keys/:id", ({ params }) => {
        updates.push(String(params.id));
        return HttpResponse.json(first);
      }),
    );
    renderSection();
    await user.click(await screen.findByRole("button", { name: "Select keys with limits" }));
    await user.click(screen.getByRole("button", { name: "Reset selected (3)" }));
    const dialog = within(screen.getByRole("alertdialog"));
    const confirm = dialog.getByRole("button", { name: "Reset usage" });
    keys = [{ ...first, name: "Renamed", keyPrefix: "sk-current" }, { ...second, limits: [] }, other];
    await user.click(confirm);

    await dialog.findByText(/Renamed \(sk-current\)/);
    expect(dialog.getAllByRole("listitem")).toHaveLength(1);
    expect(updates).toEqual([]);
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(updates).toEqual([first.id]);
  });

  it("disables a single reset when its target loses limits or write access is revoked", async () => {
    const user = userEvent.setup();
    const target = createApiKey({ name: "Alpha" });
    const update = vi.fn(() => HttpResponse.json(target));
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json([target])),
      http.patch("/api/api-keys/:id", update),
    );
    const { queryClient, rerender } = renderSection();
    await user.click(await screen.findByRole("button", { name: "Actions" }));
    await user.click(await screen.findByRole("menuitem", { name: "Reset usage" }));
    const dialog = within(screen.getByRole("alertdialog"));
    const confirm = dialog.getByRole("button", { name: "Reset usage" });
    expect(confirm).toBeEnabled();
    rerender(section(true));
    expect(confirm).toBeDisabled();
    expect(dialog.queryByText(/Alpha/)).not.toBeInTheDocument();
    rerender(section());
    act(() => {
      queryClient.setQueryData(["api-keys", "list"], [{ ...target, limits: [] }]);
    });
    await waitFor(() => expect(confirm).toBeDisabled());
    expect(dialog.queryByText(/Alpha/)).not.toBeInTheDocument();
    await user.click(confirm);
    expect(update).not.toHaveBeenCalled();
  });

  it("does not submit cached IDs if the confirmation refresh fails", async () => {
    const user = userEvent.setup();
    const key = createApiKey();
    const update = vi.fn(() => HttpResponse.json(key));
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json([key])),
      http.patch("/api/api-keys/:id", update),
    );
    renderSection();
    await user.click(await screen.findByRole("button", { name: "Select keys with limits" }));
    await user.click(screen.getByRole("button", { name: "Reset selected (1)" }));
    const dialog = within(screen.getByRole("alertdialog"));
    server.use(http.get("/api/api-keys/", () => new HttpResponse(null, { status: 503 })));
    await user.click(dialog.getByRole("button", { name: "Reset usage" }));
    expect(await dialog.findByText("Failed to load API keys")).toBeInTheDocument();
    expect(update).not.toHaveBeenCalled();
  });

  it.each(["permission", "limits"])("skips queued resets after losing %s", async (loss) => {
    const user = userEvent.setup();
    const first = createApiKey({ id: "first", name: "Alpha" });
    const second = createApiKey({ id: "second", name: "Bravo" });
    const updates: string[] = [];
    let release!: () => void;
    const pending = new Promise<void>((resolve) => { release = resolve; });
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json([first, second])),
      http.patch("/api/api-keys/:id", async ({ params }) => {
        updates.push(String(params.id));
        await pending;
        return HttpResponse.json(first);
      }),
    );
    const { queryClient, rerender } = renderSection();
    await user.click(await screen.findByRole("button", { name: "Select keys with limits" }));
    await user.click(screen.getByRole("button", { name: "Reset selected (2)" }));
    await user.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Reset usage" }));
    try {
      await waitFor(() => expect(updates).toEqual([first.id]));
      if (loss === "permission") {
        rerender(section(true));
      } else {
        queryClient.setQueryData(["api-keys", "list"], [first, { ...second, limits: [] }]);
      }
    } finally {
      release();
    }
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(updates).toEqual([first.id]);
  });

  it("only retries failed keys after a partial reset", async () => {
    const user = userEvent.setup();
    const first = createApiKey({ id: "first", name: "Alpha" });
    const second = createApiKey({ id: "second", name: "Bravo" });
    const unlimited = createApiKey({ id: "unlimited", name: "Unlimited", limits: [] });
    const updates: Array<{ keyId: string; payload: unknown }> = [];
    let fail = true;
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json([first, second, unlimited])),
      http.patch("/api/api-keys/:id", async ({ params, request }) => {
        const keyId = String(params.id);
        updates.push({ keyId, payload: await request.json() });
        if (keyId === second.id && fail) {
          return HttpResponse.json({ error: { message: "Please retry", code: "busy" } }, { status: 409 });
        }
        return HttpResponse.json(keyId === first.id ? first : second);
      }),
    );
    renderSection();

    await user.click(await screen.findByRole("button", { name: "Select keys with limits" }));
    expect(screen.getByRole("checkbox", { name: "Select Unlimited" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Reset selected (2)" }));
    const dialog = screen.getByRole("alertdialog");
    expect(within(dialog).getByText(/Alpha/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Bravo/)).toBeInTheDocument();
    expect(updates).toEqual([]);
    await user.click(within(dialog).getByRole("button", { name: "Reset usage" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Bravo: Please retry");
    expect(screen.getByRole("checkbox", { name: "Select Alpha" })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Select Bravo" })).toBeChecked();
    fail = false;
    await user.click(screen.getByRole("button", { name: "Reset selected (1)" }));
    await user.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Reset usage" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(updates).toEqual([
      { keyId: first.id, payload: { resetUsage: true } },
      { keyId: second.id, payload: { resetUsage: true } },
      { keyId: second.id, payload: { resetUsage: true } },
    ]);
  });

  it("hides reset controls from read-only operators", async () => {
    renderSection(true);
    await screen.findByRole("table");
    expect(screen.queryByRole("button", { name: "Select keys with limits" })).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });
});
