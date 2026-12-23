# Design Notes: Wave 2 (Batch 2A): Refresh App, Config, Lifecycle, and Error Handling Specs and Retire config-separation

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Absorb all observable contracts from `config-separation` before retiring it:
  - `WebComPyAppConfig` (`base_url`, `selector`, `profile`, `hydrate`, `scripts`, `plugins`, browser-wheel purity), `WebComPyServerConfig` (including lazy `plugins` factory), `WebComPyBuildConfig` (including `allow_secret_like_files` validation and `workers`), and `WorkerBuildConfig` (`dependencies`, `dependencies_from`, `package_path` validation, unknown-worker rejection) → `app-config` (`REQ-CONFIG-*`).
  - Two-file `webcompy_config.py` discovery and `WebComPyBuildConfig(app_module)` wiring → `project-config` (`REQ-PROJCFG-*`).
  - `WebComPyApp.run()` using `self.config.selector`, `WebComPyApp.__init__` signature constraints, and SSR/SSG selector HTML emission → `app` (`REQ-APP-*`) and `app-lifecycle` (`REQ-LIFECYCLE-*`).
  - Package-level structural enforcement (`webcompy` vs `webcompy_server` vs `webcompy_cli` import isolation) cross-references `package-topology-invariants` and `architecture-invariants`.
- Reconcile stale `app-lifecycle` claims (such as snapshotting `_hydrate` in `__init__`) against verified `v0.0.20` dynamic `is_live_client()` gating in `WebComPyApp`.
