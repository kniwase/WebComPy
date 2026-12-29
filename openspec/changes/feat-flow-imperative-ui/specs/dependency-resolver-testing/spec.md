## RENAMED Requirements

- FROM: `### Requirement: Worker archive webcompy.ui pruning verification [TEST-DEPRES-013]`
- TO: `### Requirement: Worker archive webcompy.ui and webcompy.flow pruning verification [TEST-DEPRES-013]`

## MODIFIED Requirements

### Requirement: Worker archive webcompy.ui and webcompy.flow pruning verification [TEST-DEPRES-013]

- **Traces**: `REQ-DEPRES-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; data-only worker (even with `import webcompy`, prunes `ui`/`flow`), UI-only/flow workers (full archive), `zipfile` inspection
- **Pass-Criteria**: SHALL hold: non-UI/non-flow archive omits `webcompy/ui/` and `webcompy/flow/` and includes `webcompy/data/`; UI-only and `webcompy.flow` workers retain `webcompy/ui/` and `webcompy/flow/`.

#### Scenario: Traced requirement 013 holds

- **WHEN** worker archives are built for a data-only worker, a UI-only worker, and a direct or transitive `webcompy.flow`-importing worker
- **THEN** `zipfile` inspection SHALL confirm exact pruning and retention criteria
