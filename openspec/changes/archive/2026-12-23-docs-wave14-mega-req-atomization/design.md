# Design: Mega-Requirement Atomization (PR 14-6)

## Atomization & ID Mapping

1. **ID Stability**: Every existing `REQ-*` ID (`001..00N`) remains anchored to its primary contract; extracted sub-contracts receive trailing sequential IDs (`MAX+1..`).
2. **Paired Acceptance Markers**: Where existing acceptance tests in `tests/acceptance/` specifically verify an extracted child contract (e.g., `matches_accept` -> `TEST-FILEIO-004`, `FakeDownloadPort` -> `TEST-FILEIO-005`, `single_file` validation -> `TEST-SINGLEHTML-005`, `storage_unavailable` -> `TEST-SINGLEHTML-006`, `load_secret_file` POSIX permissions -> `TEST-DATASRV-006`), their `@pytest.mark.spec(...)` decorator is updated in the same change without altering any assertion, passing `check_protected_tests.py --guard` cleanly because `openspec/specs/` is co-modified.
3. **Check 11 Readiness**: All 8 `-testing` deltas provide concrete equivalence/boundary classes in `- **Boundary-Classes**:` so the entire 16-spec cluster passes all 13 `audit_specs.py --extended` checks at 0 issues.
