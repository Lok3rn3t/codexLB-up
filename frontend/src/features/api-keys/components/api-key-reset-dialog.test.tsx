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
    server.use(http.get("/api/api-keys/", () => HttpResponse.json(keys)));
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

  it.each([
    ["renamed", { ...alpha, name: "Renamed" }],
    ["rotated", { ...alpha, keyPrefix: "sk-new" }],
    ["reconfigured", { ...alpha, limits: [{ ...alpha.limits[0], maxValue: 500 }] }],
  ] as const)("requires confirmation again when a key was %s", async (_, changed) => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const submit = vi.fn();
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json([changed, beta])),
      http.patch("/api/api-keys/:keyId", ({ params }) => {
        submit(params.keyId);
        return HttpResponse.json(changed);
      }),
    );
    renderWithProviders(<ApiKeyResetDialog keys={[alpha]} targets={[alpha]} disabled={false} onClose={onClose} />);
    const confirm = () => screen.getByRole("button", { name: "Reset counters (1 key)" });
    await user.click(confirm());
    expect(await screen.findByRole("alert")).toHaveTextContent("Review the updated selection");
    expect(screen.getByText(changed.name)).toBeVisible();
    expect(screen.getByText(/Tokens: .*weekly/)).toBeVisible();
    expect(screen.queryByText("Beta")).toBeNull();
    expect(submit).not.toHaveBeenCalled();
    await user.click(confirm());
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
    expect(submit.mock.calls).toEqual([["a"]]);
  });

  it("stops on a failed list refresh without sending a reset", async () => {
    const user = userEvent.setup();
    const submit = vi.fn();
    server.use(
      http.get("/api/api-keys/", () => new HttpResponse(null, { status: 503 })),
      http.patch("/api/api-keys/:keyId", () => { submit(); return HttpResponse.json(alpha); }),
    );
    renderWithProviders(<ApiKeyResetDialog keys={[alpha]} targets={[alpha]} disabled={false} onClose={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "Reset counters (1 key)" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to load API keys");
    expect(submit).not.toHaveBeenCalled();
  });

  it("requires a new confirmation when a selected key loses its limits", async () => {
    const user = userEvent.setup();
    const submit = vi.fn();
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json([alpha, { ...beta, limits: [] }])),
      http.patch("/api/api-keys/:keyId", () => { submit(); return HttpResponse.json(alpha); }),
    );
    const keys = [alpha, beta];
    renderWithProviders(<ApiKeyResetDialog keys={keys} targets={keys} disabled={false} onClose={vi.fn()} />);
    await user.click(screen.getByRole("checkbox", { name: "Select all keys with limits" }));
    await user.click(screen.getByRole("button", { name: "Reset counters (2 keys)" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Review the updated selection");
    expect(screen.queryByText("Beta")).toBeNull();
    expect(screen.getByRole("button", { name: "Reset counters (1 key)" })).toBeEnabled();
    expect(submit).not.toHaveBeenCalled();
  });

  it.each(["unmount", "disabled", "forbidden"])("stops queued groups on %s", async (reason) => {
    const user = userEvent.setup();
    const keys = Array.from({ length: 5 }, (_, i) => createApiKey({ id: String(i), name: "Key " + i }));
    let resume!: () => void;
    const gate = new Promise<void>((resolve) => { resume = resolve; });
    const calls: string[] = [];
    const onClose = vi.fn();
    server.use(
      http.get("/api/api-keys/", () => HttpResponse.json(keys)),
      http.patch("/api/api-keys/:keyId", async ({ params }) => {
        const id = String(params.keyId);
        calls.push(id);
        await gate;
        if (reason === "forbidden" && id === "0") return new HttpResponse(null, { status: 403 });
        return HttpResponse.json(keys[Number(id)]);
      }),
    );
    const dialog = (disabled: boolean) => (
      <ApiKeyResetDialog keys={keys} targets={keys} disabled={disabled} onClose={onClose} />
    );
    const view = renderWithProviders(dialog(false));
    await user.click(screen.getByRole("checkbox", { name: "Select all keys with limits" }));
    await user.click(screen.getByRole("button", { name: "Reset counters (5 keys)" }));
    try {
      await waitFor(() => expect(calls).toHaveLength(4));
      if (reason === "unmount") view.unmount();
      if (reason === "disabled") view.rerender(dialog(true));
    } finally {
      resume();
    }
    await waitFor(() => expect(view.queryClient.isMutating()).toBe(0));
    expect(calls.sort()).toEqual(["0", "1", "2", "3"]);
    if (reason === "forbidden") expect(screen.getByRole("alert")).toHaveTextContent("3 succeeded, 1 failed, 1 skipped");
    if (reason === "disabled") expect(screen.getByRole("alert")).toHaveTextContent("4 succeeded, 0 failed, 1 skipped");
    expect(onClose).not.toHaveBeenCalled();
  });
});
