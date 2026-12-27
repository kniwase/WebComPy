## MODIFIED Requirements

### Requirement: Generated pages SHALL be independent of route generation order [REQ-SSG-013]

- **Boundary**: `contract`

Each generated route's HTML, including `<style data-webcompy-css>` in `<head>` and the hydration transfer payload, SHALL NOT depend on previously generated routes; a different generation order or a subset SHALL produce identical per-route HTML except shared build metadata such as version hashes.

#### Scenario: [Contract] Page generated first vs. last

- **WHEN** a site with routes `/a` and `/b` is generated in the order `/a`, `/b`
- **AND** the same site is generated in the order `/b`, `/a`
- **THEN** the HTML for `/a` SHALL be byte-identical in both runs
- **AND** the HTML for `/b` SHALL be byte-identical in both runs

#### Scenario: [Contract] Layout-only component styles on later pages

- **WHEN** a nested route uses a lazily loaded layout that imports additional `webcompy.css`-styled components
- **THEN** pages under that route SHALL contain those components' `<style data-webcompy-css>` rules whether generated first, in the middle, or last

#### Scenario: [Contract] Payload does not accumulate across routes

- **WHEN** route `/a` loads resource `a.md` and route `/b` loads resource `b.md` during SSG with the default transfer mode
- **THEN** the `/b` payload SHALL NOT contain `a.md`, regardless of generation order

### Requirement: Scoped CSS insertion preserves @layer cascade order in single-file mode [REQ-SSG-016]

- **Boundary**: `contract`

In single-file mode, `<style data-webcompy-css>` markup SHALL be inserted immediately after the inline index stylesheet element (`<style data-webcompy-index-css>`), not after an external stylesheet link, preserving `@layer` cascade order.

#### Scenario: [Contract] Application with scoped CSS builds in single-file mode

- **WHEN** `webcompy generate --single-file` renders an app containing components styled with `webcompy.css`
- **THEN** no assertion error SHALL occur
- **AND** `<style data-webcompy-css>` markup SHALL be placed directly after `<style data-webcompy-index-css>...</style>`
