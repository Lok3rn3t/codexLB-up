## Context

GitHub rejected the labeler on [PR 87](https://github.com/Lok3rn3t/codexLB-up/actions/runs/52725894279) before creating a job. The CI workflow already covers all four PR events.

## Goals / Non-Goals

Restore metadata-only labeling without altering Actions policy, granting contributor code write access or changing issue classification.

## Decisions

Run from the default branch on a CI request. Resolve open PRs from the head repository and branch, then check repository ID, ref and commit. A fork can have an empty list of pull requests in the workflow payload. Use only numeric PR numbers returned by GitHub. Keep the labeler configuration on the trusted default branch.

## Risks / Trade-offs

A delayed event can arrive after a new push or after closure. Skip stale matches. If a fork has been deleted, skip the lookup. Neither case changes existing labels.
