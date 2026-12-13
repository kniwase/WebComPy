# Spec Delta

## ADDED Requirements

### Requirement: The wheel builder shall produce an isolated MicroPython renderer zip archive for hybrid main-thread boot

`webcompy_cli._wheel_builder` SHALL expose `make_mpy_renderer_zip(webcompy_package_dir: pathlib.Path, dest: pathlib.Path) -> pathlib.Path` emitting a deterministic content-hashed `webcompy_mpy-0+sha.{hash8}.zip` archive for `<script type="mpy">` `files` extraction. The archive SHALL contain exclusively a MicroPython-compatible `webcompy/__init__.py` namespace stub (free of `__future__`, `importlib`, and `typing` imports) and the `.py` modules under `webcompy/_mpy_renderer/`, sorted lexicographically by POSIX archive path with normalized ZIP entry metadata (`date_time == (1980, 1, 1, 0, 0, 0)`, `compress_type == ZIP_DEFLATED`, `create_system == 3`, `external_attr == (0o100644 << 16)`) and single-pass canonical SHA-256 hashing. Zero user-application modules, zero third-party dependencies, zero `.dist-info/` files, and zero CPython-only `webcompy` subpackages SHALL be included in `webcompy_mpy-0+sha.{hash8}.zip`.

#### Scenario: Building deterministic isolated MicroPython renderer archive
- **WHEN** `make_mpy_renderer_zip(webcompy_package_dir, dest)` is invoked
- **THEN** it SHALL write `webcompy_mpy-0+sha.{hash8}.zip` containing only `webcompy/__init__.py` (MicroPython-safe stub) and `webcompy/_mpy_renderer/*.py`
- **AND** importing `webcompy._mpy_renderer.boot` from the extracted archive SHALL NOT execute the full CPython `packages/webcompy/src/webcompy/__init__.py`
- **AND** repeated builds on identical `_mpy_renderer` contents SHALL produce byte-identical archives and identical `{hash8}` digests while edits outside `_mpy_renderer/` leave `{hash8}` unchanged
