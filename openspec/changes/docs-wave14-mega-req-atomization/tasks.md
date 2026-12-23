# Tasks: Wave 14-6 — Atomize Mega-Requirement Specs

- [x] **T1. Atomize `indexed-db-storage`, `file-io`, `ui-file-controls`, and `single-file-html-output` plus paired `-testing` specs (with Check 11 `Boundary-Classes`)** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-mega-req-atomization --type change --strict`
- [x] **T2. Atomize `webcompy-data-core`, `webcompy-data-local-sync`, `webcompy-data-server-core`, and `webcompy-data-connectors` plus paired `-testing` specs (with Check 11 `Boundary-Classes`)** (<= 2h)
  - Verification: Virtual-merge `audit_specs.py --strict --check-legacy --extended` across all 16 specs passes at 0 issues
- [x] **T3. Re-tag split acceptance test `@pytest.mark.spec` markers (`test_files_api.py`, `test_file_ports_and_fakes.py`, `test_single_file_html.py`, `test_webcompy_data_server_config_and_secrets.py`) without altering assertions** (<= 0.5h)
  - Verification: `python3 scripts/check_protected_tests.py && uv run python -m pytest tests/acceptance/ -q && uv run ruff check . && uv run pyright`
- [ ] **T4. Sync deltas in place to `openspec/specs/`, verify `--trace` and `--extended`, and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only indexed-db-storage indexed-db-storage-testing file-io file-io-testing ui-file-controls ui-file-controls-testing single-file-html-output single-file-html-output-testing webcompy-data-core webcompy-data-core-testing webcompy-data-local-sync webcompy-data-local-sync-testing webcompy-data-server-core webcompy-data-server-core-testing webcompy-data-connectors webcompy-data-connectors-testing --check-legacy --extended && python3 scripts/check_protected_tests.py --trace && git diff --stat -- packages/ runtime/src/ docs_app/`
