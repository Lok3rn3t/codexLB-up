import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AdvancedSettingsGroup } from "@/features/settings/components/advanced-settings-group";

function captureAnimationFrames() {
  let nextId = 0;
  const pending = new Map<number, FrameRequestCallback>();
  vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => {
    const id = ++nextId;
    pending.set(id, callback);
    return id;
  });
  vi.spyOn(window, "cancelAnimationFrame").mockImplementation((id) => {
    pending.delete(id);
  });
  return {
    pending,
    flush() {
      const callbacks = [...pending.values()];
      pending.clear();
      act(() => callbacks.forEach((callback) => callback(0)));
    },
  };
}

// Only the child re-renders when loading finishes. Query completion can happen
// before this commit without triggering another render of the parent group.
function DelayedCard() {
  const [ready, setReady] = useState(false);
  const [updates, setUpdates] = useState(0);
  return (
    <>
      <button onClick={() => setReady(true)}>Finish loading</button>
      <button onClick={() => setUpdates((value) => value + 1)}>Update card</button>
      {ready ? <section id="delayed-card">Card update {updates}</section> : <p>Loading</p>}
    </>
  );
}

function renderGroup() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <AdvancedSettingsGroup defaultOpen scrollToId="delayed-card">
        <DelayedCard />
      </AdvancedSettingsGroup>
    </QueryClientProvider>,
  );
}

describe("AdvancedSettingsGroup delayed scrolling", () => {
  afterEach(() => vi.restoreAllMocks());

  it("scrolls once when the target mounts after the initial frame", async () => {
    const frames = captureAnimationFrames();
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => {});
    renderGroup();

    frames.flush();
    expect(scroll).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Finish loading" }));
    const card = document.getElementById("delayed-card");
    expect(card).not.toBeNull();
    await waitFor(() => expect(frames.pending.size).toBe(1));
    frames.flush();

    expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: "start" });
    expect(scroll.mock.contexts).toEqual([card]);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Update card" }));
    });
    expect(frames.pending.size).toBe(0);
    expect(scroll).toHaveBeenCalledTimes(1);
  });

  it.each(["close", "unmount"])("cancels a pending scroll on %s", async (action) => {
    const frames = captureAnimationFrames();
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => {});
    const view = renderGroup();
    const group = view.container.firstElementChild;
    expect(group).not.toBeNull();
    frames.flush();
    await act(async () => {
      group?.appendChild(document.createElement("span"));
    });
    await waitFor(() => expect(frames.pending.size).toBe(1));
    const scheduled = [...frames.pending.keys()];

    if (action === "close") {
      fireEvent.click(screen.getByRole("button", { name: "Hide advanced settings" }));
    } else {
      view.unmount();
    }

    expect(scheduled.every((id) => !frames.pending.has(id))).toBe(true);
    frames.flush();

    await act(async () => {
      const target = document.createElement("section");
      target.id = "delayed-card";
      group?.appendChild(target);
    });

    expect(frames.pending.size).toBe(0);
    frames.flush();
    expect(scroll).not.toHaveBeenCalled();
  });
});
