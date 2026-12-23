# Delta for docs-e2e

## MODIFIED Requirements

### Requirement: Content-based element location in docs E2E tests [REQ-DOCSE2E-004]
- **Boundary**: `contract`

The production docs site exposes no `data-testid` hooks, so docs E2E tests SHALL locate elements with role-based and text-based selectors such as heading roles and element locators. Tests SHALL NOT require changes to production component code.

#### Scenario: [Contract] Verifying the home page heading
- **WHEN** a test navigates to `/`
- **THEN** the test SHALL locate the hero via `page.get_by_role("heading", name="Build Frontend in Python", level=1)`

#### Scenario: [Contract] Verifying a button exists on the Forms example
- **WHEN** a test navigates to `/documents/examples/forms`
- **THEN** the test SHALL locate the demo submit button by role
