# Spec Delta

## ADDED Requirements

### Requirement: Production SSR and SSG builds shall version-tag application resources for immutable caching

When building artifacts with `dev_mode=False` (production `create_asgi_app(..., mode="prod")` and `generate_static_site()`), the CLI SHALL compute a deterministic 8-character lowercase hexadecimal SHA-256 aggregate digest across all allow-listed resources (`resource_version`) whenever `resource_allow_list` is non-empty, and emit `<meta name="webcompy-resource-version" content="{resource_version}">` in generated HTML `<head>` (including when `prerender=False`). In `dev_mode=True`, `resource_version` SHALL be omitted (`None`). When `create_asgi_app(..., mode="prod")` serves `GET {base_url}_webcompy-resource/{path:path}` with a non-empty `v` query parameter, the response SHALL include `Cache-Control: public, max-age=31536000, immutable` (keeping `public, max-age=3600` for unversioned `prod` requests and `no-cache, must-revalidate` in `dev` mode).

#### Scenario: Production SSR and SSG emit deterministic resource version metadata
- **WHEN** `create_asgi_app(..., mode="prod")` or `generate_static_site()` runs for an app with allow-listed resources
- **THEN** generated HTML SHALL contain `<meta name="webcompy-resource-version" content="<8-hex>">` matching the aggregate SHA-256 digest of the resources
- **AND** editing any allow-listed resource file SHALL produce a new `resource_version` digest

#### Scenario: Versioned resource requests receive immutable headers in production ASGI server
- **WHEN** `create_asgi_app(..., mode="prod")` handles `GET /_webcompy-resource/documents/a.md?v=1234abcd`
- **THEN** the response status SHALL be `200` and `Cache-Control` SHALL be `public, max-age=31536000, immutable`
- **WHEN** `create_asgi_app(..., mode="prod")` handles `GET /_webcompy-resource/documents/a.md` without `?v=`
- **THEN** `Cache-Control` SHALL remain `public, max-age=3600`

#### Scenario: Development mode omits resource version metadata and immutable headers
- **WHEN** `create_asgi_app(..., mode="dev")` renders HTML and serves `/_webcompy-resource/*`
- **THEN** HTML SHALL NOT contain `<meta name="webcompy-resource-version" ...>`
- **AND** resource responses SHALL emit `Cache-Control: no-cache, must-revalidate`
