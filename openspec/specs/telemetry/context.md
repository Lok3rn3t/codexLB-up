# Anonymous telemetry in codexLB-up

The fork disables the upstream collector independently of deployment settings.
The lifespan in `app/main.py` leaves scheduler creation, startup and shutdown
commented out. The constant in `app/modules/telemetry/__init__.py` also gates
scheduler ticks, consent resolution, compatibility routes and both sender entry
points. There is no runtime switch. The dashboard mounts no consent UI.

An upgrade preserves any existing identity and decision. The compatibility
routes report disabled without opening the consent store or creating a preview.
No registration, activation, snapshot or opt-out request is sent. The fork
retains the upstream protocol code for merge compatibility. Only isolated
tests exercise it through the `upstream_telemetry_protocol` fixture.

The production gate is covered by `tests/unit/test_fork_telemetry_disabled.py`
and `frontend/src/__integration__/telemetry-consent-flow.test.tsx`. Local
accounting, operator-configured tracing and public metadata refresh have
separate lifecycles. See the [operator guide](../../../docs/telemetry.md).
