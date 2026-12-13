import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";

import { AccountDiagnostic } from "@/features/accounts/components/account-diagnostic";
import { createAccountSummary } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";

const endpoint = "/api/accounts/acc_primary/diagnostic";
const model = "gpt-6.3-astra";
const result = {
  model, requestedServiceTier: null, actualServiceTier: null, outcome: "completed",
  httpStatus: 200, elapsedMs: 680, firstEventMs: 0, responseCreatedMs: 91,
};
const account = createAccountSummary();
const button = (name: string) => screen.getByRole("button", { name });

async function openDialog() {
  const user = userEvent.setup();
  await user.click(button("Test response"));
  expect(screen.getByText(/account’s quota/)).toBeInTheDocument();
  expect(button("Run test")).toBeDisabled();
  const picker = screen.getByRole("combobox", { name: "Model" });
  await waitFor(() => expect(picker).toBeEnabled());
  await user.click(picker);
  expect(screen.queryByRole("option", { name: "external" })).not.toBeInTheDocument();
  expect(screen.queryByRole("option", { name: "unsupported" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("option", { name: model }));
  return user;
}

describe("AccountDiagnostic", () => {
  beforeEach(() => {
    server.use(http.get("/api/models", () => HttpResponse.json({
      models: [
        { id: model, name: "Astra" },
        { id: "gpt-6.2-sol", name: "Sol" },
        { id: "external", name: "External", sourceOnly: true },
        { id: "unsupported", name: "Unsupported", apiUnsupported: true },
      ],
    })));
  });

  it.each([
    ["Standard", null], ["Fast", "priority"], ["Ultrafast", "ultrafast"],
  ] as const)("confirms exactly one %s request and never infers the returned tier", async (label, tier) => {
    const sent: unknown[] = [];
    server.use(http.post(endpoint, async ({ request }) => {
      sent.push(await request.json());
      return HttpResponse.json({ ...result, requestedServiceTier: tier });
    }));
    const { queryClient } = renderWithProviders(<AccountDiagnostic disabled={false} account={account} />);
    expect(queryClient.getQueryData(["models"])).toBeUndefined();
    const user = await openDialog();
    await user.click(button(label));
    expect(sent).toEqual([]);
    await user.click(button("Run test"));
    expect(await screen.findByText("Response completed")).toBeInTheDocument();
    expect(screen.getByText("Unconfirmed")).toBeInTheDocument();
    expect(screen.getByText("0 ms")).toBeInTheDocument();
    expect(screen.getByText("91 ms")).toBeInTheDocument();
    expect(screen.getByText("680 ms")).toBeInTheDocument();
    expect(screen.getByText("HTTP 200")).toBeInTheDocument();
    await user.click(button(label === "Fast" ? "Standard" : "Fast"));
    expect(screen.queryByText("Response completed")).not.toBeInTheDocument();
    await user.click(button("Close"));
    await user.click(button("Test response"));
    expect(button("Run test")).toBeDisabled();
    expect(sent).toEqual([{ model, confirmUsage: true, ...(tier ? { serviceTier: tier } : {}) }]);
  });

  it("locks pending actions and distinguishes HTTP acceptance from completion and speed", async () => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    let count = 0;
    server.use(http.post(endpoint, async () => {
      count++;
      await gate;
      return HttpResponse.json({
        ...result, outcome: "incomplete", requestedServiceTier: "priority", actualServiceTier: "default",
      });
    }));
    const { rerender } = renderWithProviders(<AccountDiagnostic disabled={false} account={account} />);
    const user = await openDialog();
    await user.click(button("Fast"));
    await user.click(button("Run test"));
    try {
      expect(button("Testing…")).toBeDisabled();
      expect(button("Close")).toBeDisabled();
      expect(button("Standard")).toBeDisabled();
      await user.keyboard("{Escape}");
      expect(screen.getByRole("dialog")).toBeInTheDocument();
    } finally {
      release();
    }
    expect(await screen.findByText("The stream ended without a complete response")).toBeInTheDocument();
    expect(screen.getByText("HTTP 200")).toBeInTheDocument();
    expect(screen.getByText("Tier differs")).toBeInTheDocument();
    expect(screen.getByText("Fast (priority)")).toBeInTheDocument();
    expect(screen.getByText("default")).toBeInTheDocument();
    rerender(<AccountDiagnostic disabled={false} account={createAccountSummary({ accountId: "other" })} />);
    expect(screen.queryByText("Tier differs")).not.toBeInTheDocument();
    expect(button("Run test")).toBeDisabled();
    expect(count).toBe(1);
  });

  it("respects independent speed policies and clears stale results on a model change", async () => {
    server.use(http.post(endpoint, () => HttpResponse.json(result)));
    const { rerender } = renderWithProviders(
      <AccountDiagnostic disabled={false} account={account}
        speedPolicy={{ prohibitFastMode: true, prohibitUltrafastMode: false }} />,
    );
    const user = await openDialog();
    expect(button("Fast")).toBeDisabled();
    expect(button("Ultrafast")).toBeEnabled();
    await user.click(button("Run test"));
    await screen.findByText("Response completed");
    await user.click(screen.getByRole("combobox", { name: "Model" }));
    await user.click(screen.getByRole("option", { name: "gpt-6.2-sol" }));
    expect(screen.queryByText("Response completed")).not.toBeInTheDocument();
    await user.click(button("Ultrafast"));
    rerender(<AccountDiagnostic disabled={false} account={account}
      speedPolicy={{ prohibitFastMode: false, prohibitUltrafastMode: true }} />);
    expect(button("Fast")).toBeEnabled();
    expect(button("Ultrafast")).toBeDisabled();
    expect(button("Run test")).toBeDisabled();
  });

  it("keeps a failed request private without offering a stale result", async () => {
    let count = 0;
    server.use(http.post(endpoint, () => {
      count++;
      return HttpResponse.json({ error: { code: "unavailable", message: "private message" } }, { status: 503 });
    }));
    renderWithProviders(<AccountDiagnostic disabled={false} account={account} />);
    const user = await openDialog();
    await user.click(button("Run test"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not confirm the result");
    expect(screen.queryByText(/private message/)).not.toBeInTheDocument();
    expect(count).toBe(1);
  });

  it.each([true, false])("blocks tests without a usable model, failed catalog = %s", async (failed) => {
    server.use(http.get("/api/models", () => failed
      ? HttpResponse.error()
      : HttpResponse.json({ models: [{ id: "external", name: "External", sourceOnly: true }] })));
    renderWithProviders(<AccountDiagnostic disabled={false} account={account} />);
    await userEvent.setup().click(button("Test response"));
    expect(await screen.findByRole("alert")).toHaveTextContent(/subscription models/);
    expect(button("Run test")).toBeDisabled();
  });
});
