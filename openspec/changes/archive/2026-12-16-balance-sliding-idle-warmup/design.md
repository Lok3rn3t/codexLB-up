## Context

When a provider returns a full five hours remaining on each poll, counting from the reported start keeps elapsed time near zero. Only the first account can reach its slot.

## Decisions

Use a UTC grid of the observed window duration for moving full-window resets. Retain the provider deadline for fixed windows and for the recorded attempt. Remember which accounts have demonstrated only a long window across individual refresh slices. An unknown account stays in the roster until its own sample arrives.

## Concurrency

Two replicas may see different reset times for the same idle window. Check for an unexpired idle claim inside the existing atomic insert and account lock. A later cycle is eligible after the previous reset and the configured cooldown.
