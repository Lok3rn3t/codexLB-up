## Decisions

Use the shared dispatch reserve check after account refresh and route selection. This honors recent edits and leaves the account selection snapshot intact. For example, a 15 percent weekly reserve blocks a ping when reported usage is 85 percent.

Each cycle schedules an independent slot for every selected account. A local refusal ends that account's slot with the reserve reason and zero attempts. It does not trigger a duplicate ping on a different slot. During failover, skip protected candidates and retain the last actual failure if no further candidates qualify. Cancellation while checking policy follows the existing claim recovery path.
