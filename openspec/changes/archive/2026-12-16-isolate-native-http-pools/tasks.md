## 1. Implementation and verification

- [x] 1.1 Carry the optional account pool key through the Python request and the Rust pool lookup.
- [x] 1.2 Verify direct request propagation, protocol compatibility and separate Rust client pool entries.
- [x] 1.3 Bound cached clients and verify recency, failed construction and in-flight ownership.
- [x] 1.4 Verify compact connection reuse and account isolation on a local HTTP origin.
- [x] 1.5 Carry the local account ID through quota planner probes and automation pings while preserving the upstream account header.
- [x] 1.6 Verify account-bound and default pool selection, direct egress permission, route logging and reservation cleanup when a required proxy is unavailable.
