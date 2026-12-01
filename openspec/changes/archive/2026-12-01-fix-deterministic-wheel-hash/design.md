# Design

## Context

See `proposal.md` for motivation and root-cause analysis. Currently, `webcompy_cli._wheel_builder` discovers package directories and collects source files via unsorted `os.walk()`, merges `package_dirs` / `extra_files` in caller iteration order, creates `ZipInfo` entries without normalizing `create_system` or `external_attr`, and derives `0+sha.{hash8}` via a two-pass `_content_hash_wheel()` function that hashes the entire first-pass compressed ZIP file and then rewrites the archive. Meanwhile, adjacent helpers in `_build.py`, `_static_files.py`, and `_output.py` iterate unsorted `iterdir()` and `frozenset` / dict collections, and neither `_wheel_builder.py` nor `_build.py` prunes `.venv` / `venv` directories.

## Goals / Non-Goals

**Goals:**
- Guarantee byte-identical `.whl` outputs and deterministic `0+sha.{hash8}` filenames across repeated builds, clean checkouts, operating systems, `zlib` compression backends, dependency ordering, and unused intermediate `version` / `app_version` arguments.
- Replace the two-pass `_content_hash_wheel()` write-hash-rewrite workflow with single-pass canonical content hashing and single-pass ZIP creation.
- Prune `.venv` and `venv` directories consistently in both `_wheel_builder.py` and `_build.py`.
- Eliminate remaining non-deterministic filesystem/set iteration orders in `_build.py`, `_static_files.py`, and `_output.py`.
- Maintain 100% backward compatibility with all existing function names and signatures in `webcompy_cli._wheel_builder`.

**Non-Goals:**
- Changing the `0+sha.{hash8}` PEP 440 version format, `-py3-none-any.whl` filename structure, or `.dist-info/` file set (`METADATA`, `WHEEL`, `top_level.txt`, `RECORD`).
- Modifying PyPI packaging (`pyproject.toml`, `uv build`), `webcompy-lock.json`, or browser `micropip` installation behavior.
- Adding caching across invocations or altering `WebComPyBuildConfig` public configuration fields.

## Decisions

### 1. Canonical length-framed SHA-256 hashing before ZIP emission (instead of hashing compressed ZIP bytes)

- **Decision**: Compute `hash8` directly via a dedicated helper `_compute_canonical_wheel_hash(dist_name, payload_entries, top_levels, wheel_content) -> str` before writing any archive bytes, and remove the two-pass `_content_hash_wheel()` rewrite step.
- **Canonical digest structure**: Feed length-delimited domain-separated fields into `hashlib.sha256`:
  1. Normalized distribution name (`dist_name`)
  2. Canonical `WHEEL` metadata bytes
  3. Canonical `top_level.txt` bytes (sorted newline-terminated top-level module names)
  4. Each payload entry `(arc_path, content_bytes)` sorted lexicographically by POSIX `arc_path`
  Length-framing (`tag + uint64 big-endian byte length + raw bytes`) prevents path/content boundary ambiguity, and truncating `hexdigest()[:8]` preserves the existing `0+sha.{hash8}` naming scheme.
- **Alternatives considered**:
  - *Keep two-pass `_content_hash_wheel()` and only sort `os.walk()` / normalize `ZipInfo`*: Rejected because hashing compressed ZIP bytes remains fragile across `zlib` / `zlib-ng` compression implementations, keeps redundant double ZIP compression/disk I/O, and leaks the caller's intermediate `app_version` into the framework wheel's hash (`make_browser_webcompy_wheel()` in `_build.py` receives `app_version` from `build_config.version`).
- **Rationale**: Single-pass canonical hashing isolates content identity from compression algorithms, OS metadata, and discarded `version` arguments, and halves ZIP serialization work. Note that `_content_hash_wheel()` is module-private with no external or test callers.

### 2. Shared single-pass archive writer (`_write_wheel_archive`) and `ZipInfo` normalization

- **Decision**: Consolidate archive assembly for `make_wheel()`, `make_bundled_wheel()`, `make_browser_webcompy_wheel()`, and `make_webcompy_app_package()` onto a single helper `_write_wheel_archive(wheel_path, name, version, payload_entries, top_levels) -> pathlib.Path`, and enforce deterministic `ZipInfo` fields in `_write_zip_entry()`.
- **Normalization details**:
  - Constants in `_wheel_builder.py`:
    - `_DETERMINISTIC_DATE_TIME = (1980, 1, 1, 0, 0, 0)`
    - `_DETERMINISTIC_CREATE_SYSTEM = 3` (UNIX)
    - `_DETERMINISTIC_EXTERNAL_ATTR = 0o100644 << 16` (regular file `0644`)
  - `_write_zip_entry()` explicitly assigns `date_time`, `compress_type=zipfile.ZIP_DEFLATED`, `create_system`, and `external_attr` on every `ZipInfo`.
  - Archive payload entries (including `extra_files` in `make_bundled_wheel()`) are sorted lexicographically by `arc_path` prior to writing `.dist-info/` (`METADATA`, `WHEEL`, `top_level.txt`, `RECORD`), and `RECORD` preserves that exact emission order.
- **Alternatives considered**: Leaving `create_system` at Python's default (`0` on Windows, `3` on POSIX) and sorting only `os.walk()`. Rejected because cross-platform builds (Windows developer machines vs Linux CI containers) would still produce differing central directory headers.

### 3. Sorted discovery, collection, and multi-package deduplication

- **Decision**:
  - In `_discover_packages()`: sort `dirs[:] = sorted(d for d in dirs if not _is_excluded_dir(...))` during `os.walk()`, keep single-file module detection deterministic, and return `sorted(packages)`.
  - In `_collect_package_files()`: sort `dirs[:]` in-place, iterate `sorted(filenames)` inside `os.walk()`, keep first-seen `arc_path` deduplication, and return `sorted(files, key=lambda item: item[1])`.
  - In `make_bundled_wheel()` and `make_webcompy_app_package()`: keep first-wins deduplication across `package_dirs` (`seen: set[str]`), read bytes into `(arc_path, content_bytes)` payload pairs (combining `extra_files` in `make_bundled_wheel()` with duplicate check), and sort payload entries by `arc_path` before hashing/writing.
- **Rationale**: First-wins conflict resolution preserves existing precedence if two source trees ever overlap while guaranteeing that disjoint dependency trees (e.g., `bundled_deps=[a, b]` vs `[b, a]`) emit identical archives and identical hashes.

### 4. Pruning `.venv` and `venv` across wheel builder and resource detection

- **Decision**: Add `".venv"` and `"venv"` to both `_ALWAYS_PRUNED_DIRS` in `_wheel_builder.py` and `_ALWAYS_EXCLUDED_NAMES` in `_build.py`.
- **Alternatives considered**: Only excluding `.venv` in `_wheel_builder.py`. Rejected because `_detect_resources()` in `_build.py` walks `app_package_path.rglob("*")` using `_ALWAYS_EXCLUDED_NAMES`; keeping both allow/prune lists symmetric prevents `.venv/` or `venv/` static/HTML assets from leaking into `_webcompy-resource/` or `resource_version`.

### 5. Sorted adjacent enumerations in `_build.py`, `_static_files.py`, and `_output.py`

- **Decision**:
  - `_build.py` (`resolve_build_artifacts()`): sort `temp_path.iterdir()` by `p.name` when building `app_package_files`.
  - `_static_files.py`: sort `target.iterdir()` inside `_list_up_files()` and sort the returned tuple in `get_static_files()`.
  - `_output.py`: in `copy_static_files()`, ensure the returned tuple is sorted (`tuple(sorted(resolved_paths))`) matching its docstring even if unsorted `relative_paths` are supplied; in `materialize_build_assets()`, iterate `sorted(artifacts.app_package_files.items())`, `sorted(artifacts.wasm_asset_files.items())`, `sorted(artifacts.runtime_asset_files.items())`, `sorted(artifacts.resource_allow_list)`, and `sorted(get_styles_files().items())`.

## Risks / Trade-offs

- **[Risk] Existing deployed wheel hashes will change once on upgrade** → Because `{hash8}` transitions from compressed-ZIP SHA-256 to canonical uncompressed content SHA-256, the first build after merging produces new `{hash8}` filenames for unchanged code. This is safe and self-healing because HTML/prebuild manifests always reference the newly generated filenames via `BuildArtifacts`, invalidating stale caches once and remaining immutable thereafter.
- **[Risk] Existing unit tests or specs assuming legacy `_content_hash_wheel` internals or specific hash derivation** → Update the unit test suite (`tests/test_wheel_builder.py`, `tests/test_detect_resources.py`) to test filesystem-order shuffling (mocking `os.walk` / `iterdir`), `bundled_deps` permutations, `app_version` invariance, `ZipInfo` metadata normalization, and `.venv`/`venv` pruning directly; update `wheel-builder` and `ssg-via-ssr` specifications concurrently.
- **[Trade-off] Symlinks or non-standard permissions inside package trees** → Normalizing every ZIP member to `0644` (`0o100644 << 16`) discards executable permission bits inside browser wheels, which is desirable for pure-Python Pyodide wheels extracted in memory without POSIX execute semantics.
