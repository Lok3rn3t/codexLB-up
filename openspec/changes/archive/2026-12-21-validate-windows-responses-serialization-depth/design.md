# Platform-specific validation

The pinned Pydantic Core release uses a smaller recursion guard on Windows.
An input depth of 99 containers already fails during serialization in tests.
Use 90 to leave space for model and protocol wrappers. Reuse the existing
iterative validator for native, compatibility and compact requests. This
keeps the limit independent of request byte size. Linux retains 200.
