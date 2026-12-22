# Tasks: Wave 8: Enable Full 9-Check OpenSpec Audit CI Gate

- [ ] 1. Run `python3 scripts/audit_specs.py --strict --check-legacy` and `npx --no-install openspec validate --all --strict` across all specs; resolve any remaining violations (Target: 0 issues across Checks 1-9).
- [ ] 2. Update `.github/workflows/ci.yml` `openspec` job to run `npx --no-install openspec validate --all --strict` and `python3 scripts/audit_specs.py --strict --check-legacy`.
- [ ] 3. Verify `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` match the post-Wave-7 capability set.
- [ ] 4. Verify zero production code changes (`git diff --stat -- packages/ runtime/src/` is empty).
