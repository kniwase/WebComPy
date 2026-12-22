# Spec Delta

## ADDED Requirements

### Requirement: I18nManager shall be DI-managed and accessed via use_i18n [REQ-I18N-001]

- **Boundary**: `api`

`I18nManager` in the application DI scope SHALL hold the locale signal, message catalogs, and fallback locale. `use_i18n()` SHALL inject the manager and return the locale signal, `t`, and a locale-switching controller. With no manager provided it SHALL raise `LookupError` naming `I18nManager`; a non-manager value SHALL raise `TypeError`. Locale state SHALL live in the provided manager instance.

#### Scenario: [API] Composable returns the i18n interface

- **WHEN** a component calls `use_i18n()` in an app with a provided `I18nManager`
- **THEN** it SHALL receive the locale signal, a callable `t`, and a controller
- **AND** with no manager provided it SHALL raise `LookupError`; with a non-manager value it SHALL raise `TypeError`

### Requirement: Translations shall re-render automatically on locale switch [REQ-I18N-002]

- **Boundary**: `end-user`

`t(key, **params)` SHALL resolve messages against the current locale signal value at call time, so template interpolations using `t` SHALL register a dependency on the locale signal through normal reactive tracking. Switching locale SHALL re-render rendered translations with no subscription API and no manual refresh call.

#### Scenario: [EndUser] Locale switch updates rendered translations

- **WHEN** a template renders `{{ t("nav.home") }}` showing "Home" and the locale switches from `en` to `ja`
- **THEN** the rendered text SHALL become the Japanese message with no manual refresh call

### Requirement: Catalogs shall use nested dicts with dot-path keys and placeholder interpolation [REQ-I18N-003]

- **Boundary**: `api`

Message catalogs SHALL be mappings of locale to nested dictionaries. Keys SHALL resolve through nesting by dot path (for example `nav.home`). String messages SHALL interpolate `{param}` placeholders from keyword arguments passed to `t`. A placeholder with no matching argument SHALL render literally.

#### Scenario: [API] Dot-path resolution and interpolation

- **WHEN** the catalog is `{"en": {"greeting": "Hello, {name}!"}}` and `t("greeting", name="Alice")` runs at locale `en`
- **THEN** the result SHALL be "Hello, Alice!"

### Requirement: Pluralization shall use CLDR categories with a pipe shorthand [REQ-I18N-004]

- **Boundary**: `api`

Plural messages SHALL be dictionaries keyed by CLDR plural categories (for example `one`, `other`, `few`, `many`). `t(key, count=N)` SHALL select the category for `count` using the active locale plural rules and SHALL interpolate `count` with other parameters. When `count` is given, a pipe-separated string SHALL select its first part for category `one` and its second part otherwise.

#### Scenario: [API] English plural selection

- **WHEN** the catalog is `{"en": {"items": {"one": "{count} item", "other": "{count} items"}}}` and `t("items", count=1)` and `t("items", count=3)` run
- **THEN** the results SHALL be "1 item" and "3 items"

#### Scenario: [API] Pipe shorthand

- **WHEN** the catalog is `{"en": {"items": "{count} item|{count} items"}}` and `t("items", count=3)` runs
- **THEN** the result SHALL be "3 items"

### Requirement: Plural rules shall ship as a built-in minimal table with an opt-in Babel adapter [REQ-I18N-005]

- **Boundary**: `api`

The framework SHALL include a built-in CLDR plural-rule table covering common locales; a locale absent from the table SHALL fall back to `one`/`other` rules and emit a warning. An opt-in adapter backed by the Babel library SHALL be shipped without being imported by default; registering it SHALL provide full CLDR plural coverage in place of the built-in rules.

#### Scenario: [API] Unknown locale falls back with warning

- **WHEN** a locale absent from the built-in table is used with plural messages
- **THEN** `one`/`other` rules SHALL apply and a warning SHALL be emitted

#### Scenario: [API] Babel adapter replaces the rule source

- **WHEN** a project registers the Babel adapter and uses a locale with rich plural categories such as Russian
- **THEN** category selection SHALL follow full CLDR rules for sample values including `few`/`many` boundary cases

### Requirement: Missing keys shall resolve through the fallback chain [REQ-I18N-006]

- **Boundary**: `api`

Key resolution SHALL try the exact locale (for example `de-AT`), then its language part (`de`), then the configured fallback locale. When no catalog along that chain provides the key, `t` SHALL return the key string itself.

#### Scenario: [API] Region falls back to language

- **WHEN** the locale is `de-AT` and the key exists only under the `de` catalog
- **THEN** the `de` message SHALL be returned

#### Scenario: [API] Missing key returns the key

- **WHEN** a key exists in no catalog along the chain
- **THEN** `t` SHALL return the key string itself

### Requirement: Locale shall persist via cookie and resolve on SSR from the request cookie [REQ-I18N-007]

- **Boundary**: `contract`

The browser locale SHALL come from the locale cookie via the cookie port, else the default; switching SHALL write the cookie. SSR SHALL resolve from the request Cookie header via the cookie port, else the default. Both sides SHALL normalize identically, SHALL NOT consult `Accept-Language` or `navigator.language`, and at equal specificity SHALL select the first candidate in sorted order.

#### Scenario: [Contract] Repeat visit honors the cookie on both sides

- **WHEN** a request carries locale cookie `ja` and SSR renders the page, then the browser hydrates it
- **THEN** the server-rendered page and the hydrated page SHALL both use `ja`

#### Scenario: [Contract] Cookie-less first visit uses the default

- **WHEN** an SSR request and the browser both carry no locale cookie
- **THEN** the rendered page and the hydrated page SHALL both use the configured default locale

#### Scenario: [Contract] Unsupported cookie value normalizes to the default

- **WHEN** the locale cookie holds a value outside the supported locales with no language match
- **THEN** resolution SHALL fall back to the configured default identically on both sides

#### Scenario: [Contract] Same-language supported locales resolve deterministically

- **WHEN** supported locales include `en-GB` and `en-US` and the value is `en-CA`
- **THEN** normalization SHALL select `en-GB`, the first matching candidate in sorted order, identically on both sides

## REMOVED Requirements

### Requirement: I18nManager shall be DI-managed and accessed via use_i18n
**Reason**: Refreshed with a `[REQ-I18N-001]` identifier, a single `api` Boundary, and a body under 400 characters; the non-manager `TypeError` case from current behavior is now stated.
**Migration**: Replaced by REQ-I18N-001 in the ADDED Requirements of this delta.

### Requirement: Translations shall re-render automatically on locale switch
**Reason**: Refreshed with a `[REQ-I18N-002]` identifier, a single `end-user` Boundary, and a body under 400 characters.
**Migration**: Replaced by REQ-I18N-002 in the ADDED Requirements of this delta.

### Requirement: Catalogs shall use nested dicts with dot-path keys and placeholder interpolation
**Reason**: Refreshed with a `[REQ-I18N-003]` identifier, a single `api` Boundary, and a body under 400 characters.
**Migration**: Replaced by REQ-I18N-003 in the ADDED Requirements of this delta.

### Requirement: Pluralization shall use CLDR categories with a pipe shorthand
**Reason**: Refreshed with a `[REQ-I18N-004]` identifier, a single `api` Boundary, and a body under 400 characters; the pipe rule now states the verified category selection for every locale.
**Migration**: Replaced by REQ-I18N-004 in the ADDED Requirements of this delta.

### Requirement: Plural rules shall ship as a built-in minimal table with an opt-in Babel adapter
**Reason**: Refreshed with a `[REQ-I18N-005]` identifier, a single `api` Boundary, and a body under 400 characters; the fallback now states an emitted warning instead of a logged warning.
**Migration**: Replaced by REQ-I18N-005 in the ADDED Requirements of this delta.

### Requirement: Missing keys shall resolve through the fallback chain
**Reason**: Refreshed with a `[REQ-I18N-006]` identifier, a single `api` Boundary, and a body under 400 characters.
**Migration**: Replaced by REQ-I18N-006 in the ADDED Requirements of this delta.

### Requirement: Locale shall persist via cookie and resolve on SSR from the request cookie
**Reason**: Refreshed with a `[REQ-I18N-007]` identifier, a single `contract` Boundary, and a body under 400 characters; the over-length normalization prose is now split between the Requirement body and its scenarios.
**Migration**: Replaced by REQ-I18N-007 in the ADDED Requirements of this delta.
