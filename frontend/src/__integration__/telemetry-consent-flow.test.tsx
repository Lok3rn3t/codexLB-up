import { screen, waitFor } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { describe, expect, it, vi } from "vitest";

import App from "@/App";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";

describe("fork telemetry policy", () => {
  it.each(["/dashboard", "/settings"])("does not fetch consent or show controls on %s", async (path) => {
    const requested = vi.fn();
    server.use(
      http.all("/api/settings/telemetry", () => {
        requested();
        return HttpResponse.error();
      }),
    );

    window.history.pushState({}, "", path);
    const { queryClient } = renderWithProviders(<App />);
    await waitFor(() => expect(queryClient.getQueryState(["runtime", "version"])?.status).toBe("success"));
    expect(screen.queryByRole("dialog", { name: "Anonymous telemetry" })).not.toBeInTheDocument();
    expect(screen.queryByRole("switch", { name: "Enable anonymous telemetry" })).not.toBeInTheDocument();
    expect(requested).not.toHaveBeenCalled();
  });
});
