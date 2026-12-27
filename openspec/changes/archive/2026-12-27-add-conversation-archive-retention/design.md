# Design

## Context

Each replica writes UTC hourly gzip files in its own archive directory. Storage can fill up even with database retention enabled. A database leader can only see its own archive.

## Goals / Non-Goals

Bound full-body archive history on every replica, including idle ones. Leave request logs, credentials, replay state and recovery backups outside the file policy.

## Decisions

- Use database-only dashboard settings with nullable integer columns and shared provenance. A missing age inherits 14 days, a missing size inherits zero. An explicit zero opts out of the corresponding rule.
- Run a local sweep every minute outside the event loop and database leader gate. Start after a one-minute delay so the first tick does not compete with startup. Allow an in-flight sweep to finish at shutdown.
- Use a single metadata-only selection algorithm for the dashboard preview, scheduled deletion and an offline command. Sort by the end of each UTC bucket and charge stored bytes. Exclude future buckets and protect open or queued files. Recheck file identity before unlinking.
- Show a preview from the serving replica before confirming new deletion limits. The preview is an estimate, as files can roll over between preview and execution.

## Risks / Trade-offs

The first sweep can remove old files from existing installations. Back up archives before the upgrade. File deletion cannot be rolled back by downgrading. The size target can be exceeded by a single open file. A replica needs its own writable directory and a correct clock.
