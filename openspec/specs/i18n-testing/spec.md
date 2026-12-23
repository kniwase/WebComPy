# i18n-testing Specification

## Purpose

Verification specification for `i18n`: each requirement traces exactly one `REQ-I18N-*` requirement to deterministic pass criteria. All cases are `tier-1`: catalogs, DI scopes, and fake cookie ports run in-process, so no real browser is required.

## Requirements

### Requirement: i18n manager access verification [TEST-I18N-001]

- **Traces**: `REQ-I18N-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `use_i18n` triple return, missing manager `LookupError`, non-manager `TypeError`, manager-owned locale state
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `use_i18n()` returns the locale signal, a callable `t`, and a controller bound to the provided manager; with no manager it raises `LookupError` naming `I18nManager`; with a non-manager value it raises `TypeError`; locale state is held by the provided manager instance.

#### Scenario: Traced requirement 001 holds

- **WHEN** `use_i18n()` runs with a provided `I18nManager`, with no manager, and with a non-manager value in fake DI scopes
- **THEN** the returned triple, the `LookupError`, and the `TypeError` SHALL match expectations exactly

### Requirement: locale switch re-render verification [TEST-I18N-002]

- **Traces**: `REQ-I18N-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; call-time locale resolution, template locale-signal tracking, `en` to `ja` automatic re-render
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `t` resolves against the current locale signal value at call time, template interpolations using `t` track the locale signal, and switching locale from `en` to `ja` re-renders `{{ t("nav.home") }}` as the Japanese message with no subscription call and no manual refresh.

#### Scenario: Traced requirement 002 holds

- **WHEN** a template renders `{{ t("nav.home") }}` at locale `en` and the controller switches the locale to `ja`
- **THEN** the rendered text SHALL become the Japanese message with no refresh call

### Requirement: catalog dot-path and interpolation verification [TEST-I18N-003]

- **Traces**: `REQ-I18N-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; nested dot-path lookup, keyword placeholder interpolation, unmatched placeholder literal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dot-path keys resolve through nested catalog dictionaries, `{param}` placeholders interpolate from `t` keyword arguments, and a placeholder with no matching argument renders literally.

#### Scenario: Traced requirement 003 holds

- **WHEN** the catalog is `{"en": {"greeting": "Hello, {name}!"}}` and `t("greeting", name="Alice")` and `t("greeting")` run at locale `en`
- **THEN** the results SHALL be "Hello, Alice!" and "Hello, {name}!" respectively

### Requirement: plural selection and pipe shorthand verification [TEST-I18N-004]

- **Traces**: `REQ-I18N-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; dictionary plural category selection, interpolated count values, pipe shorthand `one` and non-`one` parts, other-only locale fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dictionary plurals select the CLDR category for `count` with `count` interpolated (`count=1` gives "1 item", `count=3` gives "3 items" in `en`), and a pipe-separated string selects its first part for category `one` and its second part otherwise, including at an other-only locale.

#### Scenario: Traced requirement 004 holds

- **WHEN** English dictionary plurals run at `count=1` and `count=3`, and pipe strings run at an other-only locale and in `en`
- **THEN** selected parts and interpolated counts SHALL match expectations exactly

### Requirement: plural rule source verification [TEST-I18N-005]

- **Traces**: `REQ-I18N-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unregistered locale `one`/`other` fallback warning, opt-in Babel adapter registration, Russian `few`/`many` boundary selection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a locale absent from the built-in table uses `one`/`other` rules and emits a warning; the Babel adapter registers full CLDR rules only when called, and after registration category selection follows full CLDR rules at Russian `few`/`many` boundary values.

#### Scenario: Traced requirement 005 holds

- **WHEN** plural messages run at an unregistered locale with warnings captured, then the Babel adapter is registered and Russian boundary counts run
- **THEN** the emitted warning, selected categories, and boundary results SHALL match expectations exactly

### Requirement: fallback chain verification [TEST-I18N-006]

- **Traces**: `REQ-I18N-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; exact-to-language fallback, language-to-configured-fallback chain, missing key string return
- **Pass-Criteria**: The traced behavior SHALL hold exactly: resolution tries the exact locale, then its language part, then the configured fallback locale, and a key absent along the whole chain returns the key string itself.

#### Scenario: Traced requirement 006 holds

- **WHEN** the locale is `de-AT` with keys present only under `de`, only under the fallback locale, and under no catalog
- **THEN** the `de` message, the fallback message, and the key string SHALL be returned respectively

### Requirement: cookie locale SSR parity verification [TEST-I18N-007]

- **Traces**: `REQ-I18N-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser cookie read and write, SSR request cookie resolution, default fallback without cookie, `Accept-Language` exclusion, equal-specificity sorted candidate selection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the browser reads the locale cookie through the cookie port else the default and writes the cookie on switch, SSR resolves from the request Cookie header else the default, `Accept-Language` is ignored, normalization is identical on both sides, and equal-specificity language matches pick the first candidate in sorted order.

#### Scenario: Traced requirement 007 holds

- **WHEN** SSR and browser sides run with cookie `ja`, with no cookie, with an unsupported cookie value, and with value `en-CA` against supported `en-GB` and `en-US`, against fake cookie ports
- **THEN** both sides SHALL resolve to `ja`, to the default, to the default, and to `en-GB` respectively
