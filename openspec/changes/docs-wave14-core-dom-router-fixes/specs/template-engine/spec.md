# Delta for template-engine

## MODIFIED Requirements

### Requirement: Pipe filters shall apply the built-in registry [REQ-TMPL-013]

- **Boundary**: `api`

`value | filter(args)` SHALL apply a built-in filter (`upper`, `lower`, `title`, `capitalize`, `trim`, `length`, `join`, `default`, `replace`, `round`, `int`, `float`, `string`, `first`, `last`, `abs`), left operand first; chaining SHALL work. Unregistered names SHALL mean bitwise-or; registry names SHALL beat context variables. No registration API SHALL exist.

| Right operand | Meaning |
| --- | --- |
| registered filter | filter application |
| unregistered name | bitwise-or |
| context name clash | registry wins |

#### Scenario: [API] Simple, argument, and chained filters

- **WHEN** `{{ name | upper }}`, `{{ items | join(', ') }}`, or `{{ name | trim | upper }}` is rendered
- **THEN** the texts `"ALICE"`, `"a, b"`, and `"ALICE"` SHALL be produced

#### Scenario: [API] Non-filter bitwise-or fallback

- **WHEN** `{{ flags | mask }}` uses `0b1100` and unregistered `mask`=`0b1010`
- **THEN** the result SHALL be `14`

#### Scenario: [API] Registry precedence

- **WHEN** `{{ name | upper }}` is rendered and the context also defines `upper`
- **THEN** the registered `upper` filter SHALL be applied

### Requirement: Static subtrees shall render identically to ordinary binding [REQ-TMPL-062]

- **Boundary**: `contract`

Purely static non-component subtrees SHALL skip eager inner `Element`/`TextElement` allocation at bind time while matching ordinary binding in tree, HTML, `textContent`, and lazy child access. Registered components SHALL disable collapsing. HTML5 boundaries (`listing`, `textarea`, `template`, `noscript`, `keygen`, `pre`, `table` bare rows) and `<svg>`/`<math>` (except `<foreignObject>`) SHALL keep browser semantics.

| Kind | Outcome |
| --- | --- |
| static, single-text, empty | skips eager inner nodes; identical output |
| component descendant | component invoked |
| boundary tags (`table`, `pre`, `listing`, `textarea`, `template`, `noscript`, `keygen`), foreign | browser-consistent; `<foreignObject>` resumes collapsing |

#### Scenario: [Contract] Nested static parity

- **WHEN** `<p>Hello <strong>world</strong> and <code>x</code></p>` binds with no matching components
- **THEN** binding SHALL avoid eager inner node allocation while matching ordinary binding in tree, HTML, and lazy children element by element

#### Scenario: [Contract] Single-text and empty parity

- **WHEN** `<p>Plain text</p>` and `<hr>` or `<div class="spacer"></div>` bind
- **THEN** single-text nodes SHALL skip eager `TextElement` allocation and HTML and `textContent` SHALL match ordinary binding exactly

#### Scenario: [Contract] Component descendant disables collapsing

- **WHEN** `<div><badge>New</badge></div>` binds with `Badge` registered
- **THEN** the `Badge` component SHALL be invoked

#### Scenario: [Contract] Boundary constructs keep browser semantics

- **WHEN** `<listing>`, `<textarea>`, `<template>`, `<noscript>`, `<keygen>`, `<table>` with bare `<tr>`, `<pre>` with leading newline, and `<svg>`/`<math>` (including `<foreignObject>`) bind
- **THEN** boundary tags SHALL bypass collapsing and namespaces, table fixups, and newlines SHALL match browser parsing for server and client rendering
