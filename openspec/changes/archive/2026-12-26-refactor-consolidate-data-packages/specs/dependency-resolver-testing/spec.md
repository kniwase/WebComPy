## ADDED Requirements

### Requirement: Four-package server-only dependency rejection verification [TEST-DEPRES-012]

- **Traces**: `REQ-DEPRES-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; rejection of `webcompy-server`, `webcompy-cli`, `webcompy-testing` across `-`/`_`/`.` variants; acceptance of `webcompy`
- **Pass-Criteria**: SHALL hold: each server-only package raises a validation error naming the package and referencing `webcompy.data`; `webcompy` passes validation.

#### Scenario: Traced requirement 012 holds

- **WHEN** dependency resolution runs against each server-only package and against `webcompy`
- **THEN** all server-only packages SHALL be rejected with diagnostic errors and `webcompy` SHALL succeed

### Requirement: Worker archive webcompy.ui pruning verification [TEST-DEPRES-013]

- **Traces**: `REQ-DEPRES-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; data-only worker (UI pruned even with `import webcompy`), direct/transitive `import webcompy.ui`, `from webcompy.ui import ...`, `from webcompy import ui` (UI retained), `zipfile` entry inspection
- **Pass-Criteria**: SHALL hold: a non-UI worker archive contains zero `webcompy/ui/` entries and includes `webcompy/data/`; direct or transitive `webcompy.ui` import forms retain `webcompy/ui/` entries.

#### Scenario: Traced requirement 013 holds

- **WHEN** worker archives are built for a data-only worker and for direct and transitive UI-importing workers
- **THEN** `zipfile` inspection SHALL confirm exact pruning and retention criteria

## REMOVED Requirements

### Requirement: Server-only workspace packages SHALL be rejected when declared in browser or worker dependencies verification [TEST-DEPRES-011]
**Reason**: Replaced by `TEST-DEPRES-012` after removing `webcompy-data-server`.
**Migration**: Run `TEST-DEPRES-012`.
