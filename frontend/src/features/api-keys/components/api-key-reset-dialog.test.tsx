import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { ApiKeyResetDialog } from "@/features/api-keys/components/api-key-reset-dialog";
import { createApiKey } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";

const alpha = createApiKey({ id: "a", name: "Alpha" });
const beta = createApiKey({ id: "b", name: "Beta" });
const free = createApiKey({ id: "c", name: "Unlimited", limits: [] });

describe("API key limit counters", () => {
  it("requires confirmation by name and count, excluding keys without limits", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const submit = vi.fn();
    server.use(http.patch("/api/api-keys/:keyId", () => { submit(); return HttpResponse.json(alpha); }));
    renderWithProviders(<ApiKeyResetDialog keys={[alpha, free]} targets={[alpha]} disabled={false} onClose={onClose} />);
    expect(screen.getByText("Alpha")).toBeVisible();
    expect(screen.getByRole("button", { name: "Reset counters (1 key)" })).toBeEnabled();
    expect(screen.queryByText("Unlimited")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onClose).toHaveBeenCalledOnce();
    expect(submit).not.toHaveBeenCalled();
  });

  it("sends only resetUsage and retries only the unsuccessful keys", async () => {
    const user = userEvent.setup();
    const keys = [alpha, beta, free];
    const requests: unknown[] = [];
    let refused = false;
    const onClose = vi.fn();
    server.use(http.patch("/api/api-keys/:keyId", async ({ params, request }) => {
      requests.push([params.keyId, await request.json()]);
      if (params.keyId === "b" && !refused) {
        refused = true;
        return HttpResponse.json({ error: { code: "busy", message: "Try again" } }, { status: 409 });
      }
      return HttpResponse.json(params.keyId === "a" ? alpha : beta);
    }));
    renderWithProviders(<ApiKeyResetDialog keys={keys} targets={keys} disabled={false} onClose={onClose} />);
    expect(screen.queryByText("Unlimited")).toBeNull();
    expect(screen.getByRole("button", { name: "Reset counters (0 keys)" })).toBeDisabled();
    await user.click(screen.getByRole("checkbox", { name: "Select Alpha" }));
    expect(screen.getByRole("button", { name: "Reset counters (1 key)" })).toBeEnabled();
    await user.click(screen.getByRole("checkbox", { name: "Select all keys with limits" }));
    await user.click(screen.getByRole("button", { name: "Reset counters (2 keys)" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("1 succeeded, 1 failed");
    expect(screen.getByRole("alert")).toHaveTextContent("Beta");
    expect(screen.queryByText("Alpha")).toBeNull();
    expect(onClose).not.toHaveBeenCalled();
    expect(requests).toHaveLength(2);
    expect(requests).toEqual(expect.arrayContaining([["a", { resetUsage: true }], ["b", { resetUsage: true }]]));
    await user.click(screen.getByRole("button", { name: "Retry 1 key" }));
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
    expect(requests.slice(2)).toEqual([["b", { resetUsage: true }]]);
  });

  it("disables submission when the selected key was removed during a refetch", () => {
    renderWithProviders(<ApiKeyResetDialog keys={[beta]} targets={[alpha]} disabled={false} onClose={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Reset counters (0 keys)" })).toBeDisabled();
    expect(screen.queryByText("Beta")).toBeNull();
  });
});
