## MODIFIED Requirements

### Requirement: append_style registration verification [TEST-APPSTYLE-001]

- **Traces**: `REQ-APPSTYLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 4 types, `PrePaintStyle`/`GlobalStyleSheet` dedup, per-app/multi-`RenderContext`, ids `0..2`, `TypeError`
- **Pass-Criteria**: SHALL emit unlayered `<style data-webcompy-dynamic="{id}">` (`0..2`), dedup `PrePaintStyle`, emit `GlobalStyleSheet` once per `RenderContext` (isolated per app), and raise `TypeError` on invalid types.

#### Scenario: Traced requirement 001 holds

- **WHEN** `app.append_style` receives duplicate `GlobalStyleSheet` before three dynamic entries (plus duplicate `PrePaintStyle`) and an invalid type, then two `RenderContext`s render for `app` plus one for a separate app
- **THEN** each `app` context SHALL emit `GlobalStyleSheet` once in `@layer app`, the separate app SHALL omit it, 0-based ids (`0..2`) SHALL stay unaffected, and invalid types SHALL raise `TypeError`
