## Dashboard verification

Two local Edge dashboards used identical synthetic SQLite records with the upstream disconnected. The first row requests priority but has no upstream confirmation. The third requests priority and receives default. The checks selected each tier filter, reloaded the page, reset the filter and opened the first request.

| 1.27.4 | Candidate |
| --- | --- |
| ![Legacy fallback label](screenshots/tiers-before.jpg) | ![Unconfirmed request with the new filter](screenshots/tiers-after.jpg) |

![The request inspector separates the requested and returned tier and shows upstream timings](screenshots/tier-details.jpg)
