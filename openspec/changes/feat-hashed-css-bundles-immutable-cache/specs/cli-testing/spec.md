## MODIFIED Requirements

### Requirement: Production SSR and SSG builds shall cache-bust framework UI and static assets via content hashes verification [TEST-CLI-029]

- **Traces**: `REQ-CLI-029`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled hashed UI CSS, hashed static CSS, `url()`/`@import` rewrite, cycle error, prod `immutable` vs dev `no-cache`, unhashed `404`, HTML placeholders, `resolve_static_asset_url`
- **Pass-Criteria**: SHALL hold: hashes equal SHA-256[:8] with no `?v=`; no `@import url(` in `index`; cycles raise; unhashed CSS returns `404`; headers and URLs match exactly.

#### Scenario: Traced requirement 029 holds

- **WHEN** prod SSR, prod SSG, dev serving, static CSS `url()`/`@import`/cycle fixtures, HTML placeholders, and `resolve_static_asset_url` are exercised
- **THEN** emitted paths, rewritten bytes, hashes, `404` responses, and `Cache-Control` headers SHALL match the stated values exactly
