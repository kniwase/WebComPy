# Delta Specification: wheel-builder

## REMOVED Requirements

### Requirement: The wheel builder shall produce an isolated MicroPython renderer zip archive for hybrid main-thread boot
**Reason**: `make_mpy_renderer_zip()` and `webcompy_mpy-0+sha.{hash8}.zip` are retired with the MicroPython renderer.
**Migration**: Build standard main-thread and per-worker archives only.
