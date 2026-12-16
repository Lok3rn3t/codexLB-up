import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { ApiKeysSection } from "./api-keys-section";
import { createApiKey } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";

function renderSection(disabled = false) {
  return renderWithProviders(
    <ApiKeysSection
      apiKeyAuthEnabled
      hideUpstreamQuotaFromApiKeys={false}
      disabled={disabled}
      onApiKeyAuthEnabledChange={vi.fn()}
      onHideUpstreamQuotaFromApiKeysChange={vi.fn()}
    />,
  );
}

describe("API key usage reset", () => {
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
