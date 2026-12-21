# Delta Specification: loading-screen

## REMOVED Requirements

### Requirement: MicroPython main-thread controller shall drive loading screen stages, watchdog, and wake-up in hybrid mode
**Reason**: `webcompy._mpy_renderer._loading` is deleted along with `_mpy_renderer/` and `runtime_mode="micropython-worker"`.
**Migration**: Use the existing main-thread loading controller until Change 2 introduces the TypeScript `LoadingController` (preserving `[data-wc-substatus]` `aria-hidden` removal and `[data-wc-reload]` behavior).
