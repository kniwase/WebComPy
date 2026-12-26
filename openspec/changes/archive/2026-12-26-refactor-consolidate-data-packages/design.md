# Design: Consolidate Data Packages into Core and Server

## Context & Architectural Trade-offs

We evaluated two package topologies before expanding `webcompy.ui` with data-analysis and scientific components:

1. **4-package consolidation (selected)**: Merge `webcompy-data` into `webcompy.data` and `webcompy-data-server` into `webcompy_server.data`, leaving `webcompy`, `webcompy-server`, `webcompy-cli`, and `webcompy-testing`.
2. **6-package status quo + separate `webcompy-ui` (rejected)**: Splits UI out to 7 packages, increasing lockstep version coordination, extras matrix complexity, and cross-package private contract churn while `webcompy.data` is only 43.9 KB zipped.

### Key Decisions

- **Lazy PEP 562 exposure**: `webcompy/__init__.py` exposes `data` lazily so applications that never touch `webcompy.data` incur zero import-time cost and never import `sqlite3`.
- **Optional `arrow` extra placement**: `pyarrow>=17.0` stays strictly optional on `webcompy-server[arrow]` and forwarded through `webcompy[arrow]` and `webcompy[all]`. Core `webcompy` retains zero external runtime dependencies.
- **Worker `.zip` pruning**: Because `webcompy.ui` accounts for ~112.8 KB zipped inside `webcompy`, worker bundling inspects the worker entry and reachable local modules; when `webcompy.ui` is not imported, `webcompy/ui/**` is omitted from the worker's bundled `webcompy` archive.
- **Clean breaking cut**: Pre-1.0 versioning (`0.0.x`) allows removing `webcompy_data` and `webcompy_data_server` cleanly without shim packages or deprecation warnings, and renaming `CONNECTOR_ENTRY_POINT_GROUP` to `"webcompy_server.data.connectors"`.

## Migration Notes

- Replace `from webcompy_data...` with `from webcompy.data...` across `packages/`, `tests/`, `docs_app/`, and `templates/`.
- Replace `from webcompy_data_server...` with `from webcompy_server.data...`.
- Update `pyproject.toml` workspace members, `scripts/bump_version.py`, `scripts/changelog_section.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/generate_api_reference.py`, `scripts/check_llms_docs.py`, GitHub Actions workflows, and `openspec/SPEC_INDEX.md`.
- Remove the standalone `webcompy_data.zip` artifact from the `local_sqlite_analytics` demo iframe since `webcompy.data` ships inside the inherited core `webcompy` archive.
