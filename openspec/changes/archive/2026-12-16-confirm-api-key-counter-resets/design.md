## Context

The existing authenticated key update accepts an explicit counter reset. Operators need the action on both key management screens with clear confirmation of its scope.

## Decisions

Share one confirmation dialog. Freeze the candidate IDs when the dialog opens and remove keys that disappear or lose their limits. Show the selected names and count. Send only `resetUsage` on the existing PATCH endpoint, with at most four updates in flight.

## Failure handling

Refresh the list after each attempt. Keep rejected keys available for a deliberate retry and remove successful keys to avoid erasing newly accrued usage. A reset recalculates limit windows and preserves the key, rules and request history.
