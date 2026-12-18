# Proxy warm-up context

## Reservations for personal use

Scheduled warm-up, planner probes and manual warm-up all consume subscription quota. A weekly reserve of 15% keeps a key from warming an account that has already used 85%. Normal and force mode skip protected accounts. Strict mode rejects the batch when a target is blocked. The final check before dispatch also catches changes while a probe waits for admission. A missing measurement leaves the reserve in effect until fresh data arrives or an operator clears it.
