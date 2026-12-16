import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AccountRoutingPanel } from "@/features/accounts/components/account-routing-panel";
import { createAccountSummary } from "@/test/mocks/factories";

describe("AccountRoutingPanel", () => {
  it("shows the limiting window independently of the account status", async () => {
    const user = userEvent.setup();
    const account = createAccountSummary({
      status: "active",
      routingBlock: "reserve",
      reserveBlock: "secondary_reached",
      reserveSecondaryPercent: 15,
      usage: { primaryRemainingPercent: 78, secondaryRemainingPercent: 15 },
      subscriptionExpiresOn: "2028-02-29",
    });
    render(<AccountRoutingPanel account={account} busy={false} />);
    expect(screen.getByText(/weekly reserve has been reached/)).toBeVisible();
    expect(screen.getByText("85% used · 15% left")).toBeVisible();
    expect(screen.getByText("0% above reserve")).toBeVisible();
    expect(screen.getByText("2028-02-29")).toHaveAttribute("dateTime", "2028-02-29");
    expect(screen.queryByRole("button", { name: /edit/i })).toBeNull();
    await user.click(screen.getByText(/Why can routing skip/));
    expect(screen.getByText(/must stay with its owner/)).toBeVisible();
  });

  it("warns before enabling reserves on windows with only historical readings", async () => {
    const user = userEvent.setup();
    const account = createAccountSummary({
      usage: { primaryRemainingPercent: 70, secondaryRemainingPercent: 80 },
      reserveUnavailableWindows: ["secondary"],
    });
    render(<AccountRoutingPanel account={account} busy={false} onSave={vi.fn()} />);
    expect(screen.getByText("30% used · 70% left")).toBeVisible();
    expect(screen.getByText("No current reading")).toBeVisible();
    expect(screen.queryByText(/80% left/)).toBeNull();
    await user.click(screen.getByRole("button", { name: /Edit subscription/ }));
    const weekly = screen.getByRole("spinbutton", { name: "Weekly reserve" });
    await user.clear(weekly);
    await user.type(weekly, "15");
    expect(screen.getByText("Blocks requests until a reading arrives.")).toBeVisible();
  });

  it("validates percentages, previews the threshold and submits only changed fields", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn().mockResolvedValue({});
    const account = createAccountSummary({
      accountId: "A", subscriptionExpiresOn: "2028-02-29", reservePrimaryPercent: 8,
      securityWorkAuthorized: true, usage: { primaryRemainingPercent: 70, secondaryRemainingPercent: 15 },
    });
    render(<AccountRoutingPanel account={account} busy={false} onSave={onSave} />);
    await user.click(screen.getByRole("button", { name: /Edit subscription/ }));
    const save = screen.getByRole("button", { name: "Save" });
    expect(save).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Clear date" }));
    const weekly = screen.getByRole("spinbutton", { name: "Weekly reserve" });
    await user.clear(weekly);
    await user.type(weekly, "101");
    expect(save).toBeDisabled();
    await user.clear(weekly);
    await user.type(weekly, "15");
    expect(screen.getByText("Stops at 85% used")).toBeVisible();
    expect(screen.getByText("Blocks new requests now.")).toBeVisible();
    await user.click(save);
    expect(onSave).toHaveBeenCalledWith("A", { subscriptionExpiresOn: null, reserveSecondaryPercent: 15 });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("keeps an unsuccessful edit available for correction and ignores other polled changes", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn().mockRejectedValue(new Error("failed"));
    const account = createAccountSummary({ accountId: "A", reserveSecondaryPercent: 10, usage: null });
    const { rerender } = render(<AccountRoutingPanel account={account} busy={false} onSave={onSave} />);
    await user.click(screen.getByRole("button", { name: /Edit subscription/ }));
    const short = screen.getByRole("spinbutton", { name: "5-hour reserve" });
    await user.clear(short);
    await user.type(short, "20");
    rerender(<AccountRoutingPanel account={{ ...account, reserveSecondaryPercent: 6 }} busy={false} onSave={onSave} />);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).toHaveBeenCalledWith("A", { reservePrimaryPercent: 20 });
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(short).toHaveValue(20);
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onSave).toHaveBeenCalledTimes(1);
  });
});
