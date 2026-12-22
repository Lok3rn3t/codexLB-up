## 1. Reproduction

- [x] 1.1 Reproduce both cancellation-check failures on CPython 3.14.10 with v1.27.10.
- [x] 1.2 Confirm that the runtime removes the extra cleanup callback.

## 2. Coverage

- [x] 2.1 Probe real cancellation independently of the abandoned callback classifier.
- [x] 2.2 Keep the actual repeated cancellation test and inject a deterministic leak on every runtime.
- [x] 2.3 Confirm live callbacks, unrelated callbacks and cleanup after cancellation.

## 3. Verification

- [x] 3.1 Run the scheduler and the bridge lifecycle tests on CPython 3.13 and 3.14.
- [x] 3.2 Validate the change and synchronize the capability specification.
