## MODIFIED Requirements

### Requirement: append_style registration verification [TEST-APPSTYLE-001]

- **Traces**: `REQ-APPSTYLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `str`/`Computed[str]`/`PrePaintStyle` (+ dedup)/`GlobalStyleSheet` (+ dedup), ids `0..2`, invalid `TypeError`
- **Pass-Criteria**: SHALL emit unlayered `<style data-webcompy-dynamic="{id}">` (`0..2`), dedup equal `PrePaintStyle`, emit `GlobalStyleSheet` once in `@layer app`, and raise `TypeError` on invalid types.

#### Scenario: Traced requirement 001 holds

- **WHEN** `app.append_style` is called with all four accepted types (including duplicate `PrePaintStyle` and `GlobalStyleSheet`), three distinct dynamic entries, and an unsupported type
- **THEN** layer placement, 0-based ids, deduplication, emitted CSS text, and `TypeError` SHALL satisfy the pass criteria
