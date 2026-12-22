# Spec Delta

## ADDED Requirements

### Requirement: Template parsing shall return exactly one root element [REQ-TMPL-001]

- **Boundary**: `api`

`render_template(source, context=None)` SHALL parse an HTML string and return exactly one root `Element`. Whitespace-only top-level text SHALL be skipped.

#### Scenario: [API] Basic tree

- **WHEN** `render_template("<div><p>Hello</p></div>", {})` is called
- **THEN** it SHALL return `Element("div", {}, [Element("p", {}, [TextElement("Hello")])])`

#### Scenario: [API] Surrounding whitespace skipped

- **WHEN** whitespace-only text surrounds the single root element
- **THEN** that text SHALL be skipped and the root element SHALL be returned

#### Scenario: [API] Multiple roots or stray text rejected

- **WHEN** the source has two top-level elements or non-whitespace top-level text
- **THEN** `WebComPyException` SHALL be raised stating exactly one root element is required

### Requirement: Void and self-closing tags shall not open child scope [REQ-TMPL-002]

- **Boundary**: `contract`

Void elements SHALL NOT open a child scope. The trailing-slash form SHALL produce the same node as the void form.
| Form | Produced node |
| --- | --- |
| `<br>` | newline element (`<br>`) |
| `<img>`, `<input>` | `Element` with attributes, no children expected |
| `<img ... />` | same `Element` as the void form |

#### Scenario: [Contract] Void elements

- **WHEN** `<br>`, `<img src="x">`, and `<input type="text">` appear
- **THEN** `<br>` SHALL produce a newline node and the others SHALL produce `Element` nodes with their attributes

#### Scenario: [Contract] Self-closing equivalence

- **WHEN** `<img src="x" />` appears
- **THEN** an `Element` SHALL be created and no scope SHALL remain open for following siblings

### Requirement: Boolean attributes shall preserve value distinction [REQ-TMPL-003]

- **Boundary**: `api`

An attribute without a value SHALL become `True`. An explicit value, including the empty string, SHALL remain a string.
| Source form | Attribute value |
| --- | --- |
| `<input disabled>` | `True` |
| `<input disabled="disabled">` | `"disabled"` |
| `<img alt="">` | `""` |

#### Scenario: [API] Bare boolean attribute

- **WHEN** `<input disabled>` appears
- **THEN** the attribute SHALL be `{"disabled": True}`

#### Scenario: [API] Valued attributes stay strings

- **WHEN** `<input disabled="disabled">` or `<img alt="">` appears
- **THEN** the attribute SHALL be `"disabled"` or `""` respectively, never `True`

### Requirement: HTML comments shall produce no nodes [REQ-TMPL-004]

- **Boundary**: `contract`

HTML comments SHALL be ignored during parsing and SHALL NOT produce any node in the element tree.

#### Scenario: [Contract] Comment ignored

- **WHEN** the source contains `<!-- note -->`
- **THEN** no node SHALL be created for the comment and siblings SHALL be unaffected

### Requirement: Content-bearing raw tags shall be rejected [REQ-TMPL-005]

- **Boundary**: `api`

`<script>`, `<style>`, `<iframe>`, `<noembed>`, `<noframes>`, and `<xmp>` SHALL raise `WebComPyException`. The `<script>` message SHALL recommend the framework raw-body and scoped-style alternatives.

#### Scenario: [API] Script rejected with guidance

- **WHEN** the source contains `<script>alert(1)</script>`
- **THEN** `WebComPyException` SHALL be raised recommending `scoped_style` or `raw_html`

#### Scenario: [API] Other listed tags rejected

- **WHEN** the source contains `<style>`, `<iframe>`, `<noembed>`, `<noframes>`, or `<xmp>`
- **THEN** `WebComPyException` SHALL be raised for each listed tag

### Requirement: Text interpolation shall resolve values by kind [REQ-TMPL-006]

- **Boundary**: `api`

`{{ path }}` and `{{ expression }}` in text SHALL resolve against the context. The resolved value kind SHALL determine the produced node.
| Resolved value | Produced child |
| --- | --- |
| plain string or number | static text |
| single-segment `Signal` | reactive text bound to that signal |
| `Element` or `Component` | that node as a direct child |
| `None` | nothing at that position |
| dotted dict key or object attribute | static text of the resolved value |

#### Scenario: [API] Signal text stays reactive

- **WHEN** `<p>{{ count }}</p>` is rendered with `Signal(5)`
- **THEN** a text node bound to the signal SHALL be produced

#### Scenario: [API] Plain and node values

- **WHEN** `{{ name }}` is a string, or `{{ card }}` is an `Element` or `Component`
- **THEN** static text SHALL be produced for the string and the node SHALL be a direct child for the element

#### Scenario: [API] Missing variable named

- **WHEN** `{{ undefined_var }}` is not in the context
- **THEN** `KeyError` SHALL be raised listing the available variable names

#### Scenario: [API] None inserts nothing

- **WHEN** a `{{ }}` value is `None`
- **THEN** nothing SHALL be inserted at that position

### Requirement: Hyphenated tags shall resolve as components [REQ-TMPL-007]

- **Boundary**: `api`

Non-HTML tags SHALL convert kebab-case to PascalCase and look up registered components; HTML tags SHALL never look up. A hyphenated miss SHALL raise `WebComPyException` naming the lookup, available names, and the PascalCase rule.

| Tag kind | Outcome |
| --- | --- |
| registered | component instance |
| hyphenated miss | `WebComPyException` |
| non-hyphenated unknown | plain `Element` |
| self-closing component | empty default slot |

#### Scenario: [API] Component resolved

- **WHEN** `<user-card>` is used and `UserCard` is registered
- **THEN** a `UserCard` instance SHALL be embedded as a child

#### Scenario: [API] Hyphenated miss rejected

- **WHEN** `<my-widget>` is used with no matching component
- **THEN** `WebComPyException` SHALL include `MyWidget`, the available names, and the PascalCase guidance

#### Scenario: [API] Unknown plain tag and self-closing component

- **WHEN** `<widget>` is unregistered, or `<user-card title="Hi" />` is registered
- **THEN** `<widget>` SHALL be a plain `Element` and the component SHALL receive no default slot content

### Requirement: Component attributes shall become static or dynamic props [REQ-TMPL-008]

- **Boundary**: `api`

Plain attributes SHALL be literal props; colon attributes SHALL be dynamic props with kebab-case names converted to snake_case. Interpolated props SHALL be reactive only with a referenced signal.

| Form | Prop |
| --- | --- |
| `title="Hello"` | `"Hello"` |
| `:count="n"` | context value, signal kept |
| `:item-count="items"` | `item_count` key |
| interpolated, signal | reactive prop |
| interpolated, plain | static string |

#### Scenario: [API] Static and dynamic props

- **WHEN** `<user-card title="Hello" :count="n" :item-count="items">` is rendered
- **THEN** props SHALL be `{"title": "Hello", "count": n, "item_count": items}` with a signal value preserved

#### Scenario: [API] Interpolated prop reactivity

- **WHEN** `title="Hello {{ name }}"` uses a signal, then a plain string
- **THEN** the signal case SHALL update reactively and the plain case SHALL be the static string

### Requirement: Component body shall be passed as the default slot [REQ-TMPL-009]

- **Boundary**: `api`

Component children SHALL be parsed and passed as the default slot content. Multiple children SHALL be wrapped in one fragment for the slot.

#### Scenario: [API] Single default slot child

- **WHEN** `<user-card title="Hi"><p>Content</p></user-card>` is rendered
- **THEN** the `default` slot SHALL produce the paragraph element

#### Scenario: [API] Multiple default slot children

- **WHEN** the component body has multiple elements
- **THEN** the slot SHALL produce one fragment containing all children in order

### Requirement: Attribute interpolation shall be reactive only with signals [REQ-TMPL-010]

- **Boundary**: `api`

`{{ }}` in attributes SHALL accept the safe subset. Any signal SHALL make the value reactive; otherwise it SHALL be static. `None` SHALL contribute empty text.

| Values | Result |
| --- | --- |
| signal(s) | reactive computed |
| plain string or int | converted static string |
| `None` with literal | literal plus empty |

#### Scenario: [API] Single and mixed signal attributes

- **WHEN** `class="{{ cls }}"` or `class="card {{ cls }}"` uses `Signal("active")`
- **THEN** a reactive computed attribute SHALL be produced and SHALL update when the signal changes

#### Scenario: [API] Multiple signals in one attribute

- **WHEN** `data-label="{{ a }} {{ b }}"` uses two signals
- **THEN** one computed value depending on both signals SHALL update when either changes

#### Scenario: [API] Static attribute values

- **WHEN** `class="{{ cls }}"` uses a plain string, or `data-index="{{ idx }}"` uses `42`
- **THEN** the static values `"static-string"` and `"42"` SHALL be produced with no computed wrapper

#### Scenario: [API] None and signal expressions

- **WHEN** `class="card {{ cls }}"` uses `None`, or `style="width: {{ ratio * 100 }}%"` uses `Signal(0.5)`
- **THEN** the first SHALL be `"card "` and the second SHALL be a reactive `"width: 50%"`

### Requirement: Template expressions shall accept only the safe subset [REQ-TMPL-011]

- **Boundary**: `api`

Holes SHALL accept arithmetic, boolean, comparison, conditional, subscript, attribute, name or attribute calls, and list, tuple, dict, and set literals. Comprehensions, lambdas, walrus, and underscore-prefixed attributes SHALL raise `WebComPyException` at compile time.

| Construct | Outcome |
| --- | --- |
| allowed | evaluated |
| comprehension, lambda, walrus | compile rejection |
| underscore attribute | compile rejection |
| syntax error | rejection with detail |

#### Scenario: [API] Arithmetic, subscript, and call

- **WHEN** `<p>{{ count + 1 }}</p>`, `{{ items[0] }}`, or `{{ name.upper() }}` is rendered
- **THEN** the texts `"6"`, `"a"`, and `"ALICE"` SHALL be produced for the matching contexts

#### Scenario: [API] Rejected constructs

- **WHEN** `{{ [x for x in items] }}`, `{{ (lambda: 1)() }}`, or `{{ x.__class__ }}` appears
- **THEN** `WebComPyException` SHALL be raised at compile time naming the unsupported construct

#### Scenario: [API] Syntax error at compile time

- **WHEN** `{{ count + }}` appears
- **THEN** `WebComPyException` SHALL be raised at compile time with the parse failure detail

### Requirement: Hole boundaries shall respect nesting and string literals [REQ-TMPL-012]

- **Boundary**: `contract`

Hole extraction SHALL track brace nesting and SHALL skip braces inside string literals, so nested dict literals and brace characters in strings form exactly one hole.

#### Scenario: [Contract] Nested dict literal is one hole

- **WHEN** the source contains `{{ {'a': {'b': 2}}['a']['b'] }}`
- **THEN** one hole SHALL be extracted and SHALL evaluate to `2`

#### Scenario: [Contract] Braces inside strings stay inside

- **WHEN** a hole contains a string literal holding `}` or `{{` characters
- **THEN** the hole SHALL end only at its closing delimiter and SHALL evaluate as one expression

### Requirement: Pipe filters shall apply the built-in registry [REQ-TMPL-013]

- **Boundary**: `api`

`value | filter(args)` SHALL apply a built-in filter, left operand first; chaining SHALL work. Unregistered right operands SHALL mean bitwise-or. Registry names SHALL beat same-named context variables. No registration entry point SHALL exist.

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

### Requirement: Signal expressions shall re-evaluate reactively [REQ-TMPL-014]

- **Boundary**: `api`

A plain path ending in a signal SHALL pass it through. A dotted path crossing a signal SHALL re-resolve reactively. Signal-bearing expressions SHALL re-evaluate; signal-free ones SHALL evaluate once. Reads during evaluation SHALL register dependencies.

| Form | Binding |
| --- | --- |
| final signal | pass-through |
| crossing signal | reactive re-resolution |
| signal expression | reactive re-evaluation |
| no signal | one-time value |

#### Scenario: [API] Reactive arithmetic

- **WHEN** `<p>{{ count + 1 }}</p>` uses `Signal(5)` and the signal becomes `10`
- **THEN** the text SHALL change from `"6"` to `"11"`

#### Scenario: [API] Plain path pass-through

- **WHEN** `<p>{{ count }}</p>` uses `Signal(5)`
- **THEN** the signal SHALL be passed through unwrapped, not wrapped in a computed value

#### Scenario: [API] Signal-free expression is static

- **WHEN** `<p>{{ a + b }}</p>` uses plain `1` and `2`
- **THEN** the static text `"3"` SHALL be produced with no computed wrapper

#### Scenario: [API] Crossing-signal paths re-resolve

- **WHEN** `{{ user.profile.name }}` crosses a signal, or `{{ user.name + '!' }}` reads a signal value
- **THEN** the rendered text SHALL update when the crossed or read signal changes

### Requirement: Template comments shall be stripped before parsing [REQ-TMPL-015]

- **Boundary**: `contract`

`{# ... #}` spans SHALL be removed before parsing in both template and Markdown paths and SHALL NOT produce nodes. Spans inside raw blocks SHALL be preserved as literal text.

#### Scenario: [Contract] Comment removed including nested syntax

- **WHEN** `<p>Hello {# note #} World</p>` or `{# {{ x }} {% if y %} #}<p>ok</p>` is rendered
- **THEN** only the surrounding real content SHALL render, with no comment node

#### Scenario: [Contract] Comment inside raw preserved

- **WHEN** `{% raw %}{# not a comment #}{% endraw %}` is rendered
- **THEN** the literal `{# not a comment #}` SHALL be rendered

### Requirement: Raw blocks shall emit literal template syntax [REQ-TMPL-016]

- **Boundary**: `api`

`{% raw %}...{% endraw %}` content SHALL be emitted without hole, directive, or comment processing. HTML tags inside SHALL still parse as elements. An unclosed raw block SHALL raise `WebComPyException` at compile time.

#### Scenario: [API] Literal holes and directives

- **WHEN** `{% raw %}{{ not_a_var }}{% endraw %}` or `{% raw %}{% if x %}{% endraw %}` is rendered
- **THEN** the literal text SHALL be rendered with no lookup or conditional execution

#### Scenario: [API] Tags inside raw still parse

- **WHEN** `{% raw %}<b>{{ x }}</b>{% endraw %}` is rendered
- **THEN** a `<b>` element SHALL be created containing literal `{{ x }}`

#### Scenario: [API] Unclosed raw rejected

- **WHEN** `{% raw %}{{ x }}` has no `{% endraw %}`
- **THEN** `WebComPyException` SHALL be raised at compile time

### Requirement: Event attributes shall bind context callables [REQ-TMPL-017]

- **Boundary**: `api`

`@event="name"` SHALL resolve the named callable from the context and register it for that event. A missing name SHALL raise `KeyError`. Interpolation inside the value SHALL raise `WebComPyException`. A non-callable value SHALL raise `WebComPyException` naming the observed type.

#### Scenario: [API] Click handler bound

- **WHEN** `<button @click="on_click">Btn</button>` is rendered with a callable `on_click`
- **THEN** the element SHALL have `events={"click": handler}`

#### Scenario: [API] Missing handler

- **WHEN** `@click="missing_handler"` names no context entry
- **THEN** `KeyError` SHALL be raised

#### Scenario: [API] Interpolation and non-callable rejected

- **WHEN** `@click="{{ handler }}"` is used, or the named value is not callable
- **THEN** `WebComPyException` SHALL be raised in each case, naming the observed type for the non-callable case

### Requirement: Ref attributes shall bind DOM node references [REQ-TMPL-018]

- **Boundary**: `api`

`:ref="name"` SHALL resolve the named `DomNodeRef` from the context and set it as the element reference. Interpolation inside the value SHALL raise `WebComPyException` at bind time.

#### Scenario: [API] Ref bound

- **WHEN** `<input :ref="my_ref">` is rendered with a `DomNodeRef`
- **THEN** the element SHALL carry that reference object

#### Scenario: [API] Ref interpolation rejected

- **WHEN** `:ref="{{ ref_var }}"` is used
- **THEN** `WebComPyException` SHALL state that interpolation is not supported in `:ref` attributes

### Requirement: Template context shall accept a locals mapping [REQ-TMPL-019]

- **Boundary**: `api`

The context argument SHALL accept the mapping returned by `locals()` inside a component setup function, enabling implicit variable capture.

#### Scenario: [API] Locals capture

- **WHEN** `render_template("<p>{{ count }}</p>", locals())` runs where `count` is a setup local
- **THEN** `count` SHALL be accessible from the template

### Requirement: Repeated compilation shall reuse the compiled form [REQ-TMPL-020]

- **Boundary**: `contract`

Identical template sources SHALL reuse one compiled form. Repeated rendering of the same source SHALL produce equal element trees without requiring re-parsing.

#### Scenario: [Contract] Same source renders equally

- **WHEN** the same template string is rendered twice
- **THEN** both trees SHALL be equal and the second render SHALL reuse the compiled form

### Requirement: Common indentation shall be removed before parsing [REQ-TMPL-021]

- **Boundary**: `contract`

Sources SHALL have common leading indentation removed before parsing and SHALL be normalized for cache lookup, so sources differing only by common indentation SHALL render equal trees.

#### Scenario: [Contract] Dedented rendering

- **WHEN** an indented triple-quoted template source is rendered
- **THEN** common leading whitespace SHALL be removed and the tree SHALL equal the unindented rendering

### Requirement: Unknown non-hyphenated tags shall remain plain elements [REQ-TMPL-022]

- **Boundary**: `contract`

A tag absent from the HTML tag set and from registered components SHALL be a plain element when it contains no hyphen. A hyphenated miss SHALL raise `WebComPyException` listing available component names.

#### Scenario: [Contract] Non-hyphenated unknown tag

- **WHEN** `<widget>text</widget>` matches no HTML tag or component
- **THEN** `Element("widget", {}, [TextElement("text")])` SHALL be created

#### Scenario: [Contract] Hyphenated unknown tag

- **WHEN** `<my-widget>text</my-widget>` has no registered `MyWidget`
- **THEN** `WebComPyException` SHALL be raised listing available component names

### Requirement: Fragments shall render children without a wrapper node [REQ-TMPL-023]

- **Boundary**: `contract`

A fragment SHALL have no DOM node of its own and SHALL render its children in order inside the parent element. Zero children SHALL render nothing in fresh rendering and in hydration, with no error.
| Child count | Rendered result |
| --- | --- |
| zero | no DOM nodes |
| one | that child in the parent |
| many | all children in order, no wrapper |

#### Scenario: [Contract] Many children without wrapper

- **WHEN** a fragment with paragraph and span children is rendered inside a `div`
- **THEN** both children SHALL be direct children of the `div` with no wrapper node

#### Scenario: [Contract] Zero and one child

- **WHEN** a fragment with zero children is rendered or hydrated, or with exactly one child
- **THEN** zero SHALL create no nodes and raise no error; one SHALL render that child normally

### Requirement: Conditional blocks shall select branches reactively or statically [REQ-TMPL-024]

- **Boundary**: `api`

`{% if %}`, `{% elif %}`, and `{% else %}` SHALL select the first truthy branch. Signal conditions SHALL update reactively; plain conditions SHALL evaluate once. A missing `{% endif %}` SHALL raise.

| Condition | Binding |
| --- | --- |
| signal or expression | reactive |
| plain truthy or falsy | static |
| mixed chain | reactive path |

#### Scenario: [API] Reactive branches

- **WHEN** `{% if show %}...{% endif %}` uses a signal, or `{% if count > 3 %}` uses `Signal(5)`
- **THEN** the branch SHALL toggle reactively when the signal changes

#### Scenario: [API] Static branches and chains

- **WHEN** `{% if a %}A{% elif b %}B{% else %}C{% endif %}` uses plain values
- **THEN** the first truthy branch, or the `{% else %}` branch, SHALL be included exactly once

#### Scenario: [API] Missing endif rejected

- **WHEN** `{% if x %}...` has no matching `{% endif %}`
- **THEN** `WebComPyException` SHALL be raised

### Requirement: Iteration blocks shall expand iterables reactively or statically [REQ-TMPL-025]

- **Boundary**: `api`

`{% for %}` SHALL iterate the target. Reactive collections and signal expressions SHALL update reactively; plain collections SHALL expand once. One-variable dict iteration SHALL bind values; two-variable form SHALL bind key and value.

| Iterable | Binding |
| --- | --- |
| reactive list or dict | reactive rows |
| signal expression | reactive rows |
| plain collection | one-time expansion |
| dict, one variable | values |
| dict, two variables | key plus value |

#### Scenario: [API] Reactive list rows

- **WHEN** `{% for item in items %}<p>{{ item.name }}</p>{% endfor %}` uses a `ReactiveList`
- **THEN** rows SHALL update when items are added or removed, with `item` bound in each body

#### Scenario: [API] Static list expansion

- **WHEN** the same loop uses a plain list
- **THEN** children SHALL be produced once with the same values and no reactive wrapper

#### Scenario: [API] Dict unpacking and element values

- **WHEN** `{% for key, value in my_dict %}` uses a `ReactiveDict`, including an `Element` value
- **THEN** both variables SHALL be bound reactively and the element SHALL be a direct child, not stringified

#### Scenario: [API] Signal expression iterable and nesting

- **WHEN** `{% for item in items[:3] %}` uses a reactive source, with a nested per-item `{% if %}`
- **THEN** rows SHALL update reactively and the inner condition SHALL evaluate per iteration

#### Scenario: [API] Missing endfor rejected

- **WHEN** `{% for item in items %}...` has no matching `{% endfor %}`
- **THEN** `WebComPyException` SHALL be raised

### Requirement: Loop metadata shall reflect current position [REQ-TMPL-026]

- **Boundary**: `api`

Inside a loop body, `loop` SHALL expose `index`, `index0`, `revindex`, `revindex0`, `first`, `last`, and `length` for the current item in static, reactive-list, reactive-dict, and Markdown list-body loops.
| Attribute | Meaning |
| --- | --- |
| `index` / `index0` | 1-based / 0-based position |
| `revindex` / `revindex0` | 1-based / 0-based position from the end |
| `first` / `last` | boundary flags |
| `length` | total iteration count |

#### Scenario: [API] Static metadata values

- **WHEN** a static loop renders `{{ loop.index }}`, `{{ loop.first }}`, and `{{ loop.last }}` over three items
- **THEN** positions SHALL be 1, 2, 3 with first and last true only at their boundaries

#### Scenario: [API] Reactive updates after mutation

- **WHEN** a `ReactiveList` gains an item, or a `ReactiveDict` is reordered reusing children
- **THEN** positions, lengths, and flags SHALL show the new exact values without stale metadata

#### Scenario: [API] Markdown list-body metadata

- **WHEN** a Markdown list-body loop references `{{ loop.index }}`
- **THEN** each iteration SHALL render its 1-based position

### Requirement: Inner loop metadata shall shadow outer metadata [REQ-TMPL-027]

- **Boundary**: `api`

In nested loops the inner `loop` SHALL shadow the outer `loop` inside the inner body. A loop variable named `loop` SHALL shadow the metadata object. Outside any loop, a context variable named `loop` SHALL be unaffected.

#### Scenario: [API] Nested innermost wins

- **WHEN** nested loops both reference `{{ loop.index }}`
- **THEN** the inner reference SHALL resolve to the inner position

#### Scenario: [API] User variable named loop

- **WHEN** `{% for loop in items %}{{ loop }}{% endfor %}` runs, and a context `loop` is used outside any loop
- **THEN** inside SHALL resolve to each item; outside SHALL resolve to the context value

### Requirement: Unsupported inheritance directives shall be rejected [REQ-TMPL-028]

- **Boundary**: `api`

Recognized but unsupported directives `extends`, `block`, `macro`, `call`, `include`, `import`, `from`, `set`, `with`, `filter`, `do`, `trans`, `pluralize`, `autoescape`, and `debug` SHALL raise `WebComPyException` at compile time stating the directive is not supported, in template and Markdown paths.

#### Scenario: [API] Extends rejected

- **WHEN** the source contains `{% extends "base.html" %}`
- **THEN** `WebComPyException` SHALL state that `{% extends %}` is not supported

#### Scenario: [API] Block rejected in Markdown

- **WHEN** Markdown source contains `{% block content %}`
- **THEN** `WebComPyException` SHALL state that the directive is not supported

### Requirement: Unknown directives shall be rejected [REQ-TMPL-029]

- **Boundary**: `api`

A directive matching neither the supported set nor the known-unsupported set SHALL raise `WebComPyException` at compile time identifying it as unknown. Literal output SHALL remain available through raw blocks. Directive-like text inside attribute values SHALL remain literal.

#### Scenario: [API] Typo directive rejected

- **WHEN** the source contains `{% endfo %}`
- **THEN** `WebComPyException` SHALL identify the unknown directive

#### Scenario: [API] Literal forms preserved

- **WHEN** `{% raw %}{% anything %}{% endraw %}` or `<div title="{% extends %}">` is rendered
- **THEN** the text SHALL render literally with no directive error

### Requirement: CSS text shall parse into selector-keyed style dictionaries [REQ-TMPL-030]

- **Boundary**: `api`

`css_text(source)` SHALL return selector-keyed nested dictionaries matching the scoped-style type, after dedent. Comments SHALL be stripped; parenthesized colons SHALL NOT split declarations.

| Construct | Key shape |
| --- | --- |
| pseudo or combinator rule | full selector key |
| nested pseudo rule | nested parent key |
| media, supports, container | at-rule key |
| keyframes | stops under keyframes key |

#### Scenario: [API] Selectors, pseudo-classes, and combinators

- **WHEN** `css_text` receives `.btn`, `.btn:hover`, and `.a > .b` rules
- **THEN** each SHALL return its selector key with the exact declarations

#### Scenario: [API] Nested and at-rules

- **WHEN** `css_text` receives an implicit `:hover` nest, nested media plus supports, and `@keyframes spin`
- **THEN** nested dictionaries SHALL mirror the nesting with exact stop and declaration values

#### Scenario: [API] Comments and parenthesized colons

- **WHEN** `css_text` receives a leading comment and `@media (max-width: 768px)`
- **THEN** comments SHALL be absent and the media prelude SHALL remain one key

#### Scenario: [API] File composition through load_text

- **WHEN** css text is obtained with `load_text` in an async setup then passed to `css_text`
- **THEN** the server SHALL record the read for hydration and the browser SHALL resolve the same text from the payload

### Requirement: CSS text templates shall resolve holes before parsing [REQ-TMPL-031]

- **Boundary**: `api`

`css_text_template(source, context)` SHALL return a synchronous factory. Each call SHALL resolve holes by reading signal values, then parse the resolved text. The factory SHALL NOT create its own computed wrapper; wrapping it for reactive scoped styling SHALL make the style update when a referenced signal changes.

#### Scenario: [API] Factory resolves before parsing

- **WHEN** the factory for `.btn { color: {{ color }}; }` with `Signal("blue")` is called
- **THEN** it SHALL return `{".btn": {"color": "blue"}}`

#### Scenario: [API] Reactive style updates

- **WHEN** the factory is wrapped for reactive scoped styling and the signal changes
- **THEN** the style element SHALL re-resolve and re-parse to the new exact declarations

### Requirement: CSS text helpers shall be importable from the template package [REQ-TMPL-032]

- **Boundary**: `api`

Both `css_text` and `css_text_template` SHALL be importable from `webcompy.template`.

#### Scenario: [API] Import succeeds

- **WHEN** a module executes `from webcompy.template import css_text, css_text_template`
- **THEN** both names SHALL be available and callable

### Requirement: Block Markdown shall convert to HTML per CommonMark and GFM blocks [REQ-TMPL-033]

- **Boundary**: `contract`

The built-in parser SHALL follow CommonMark blocks plus GFM tables and task lists. It SHALL NOT dedent; the entry point SHALL dedent multi-line sources. Tabs SHALL use 4-column stops with partial tabs.

| Construct | Output |
| --- | --- |
| ATX or setext heading | `h1` to `h6` |
| fenced or indented code | `pre` with `code` |
| lists | `start` when not 1 |
| table or task item | GFM markup, checkbox |

#### Scenario: [Contract] Headings

- **WHEN** source contains `# Title`, `## Title ##`, `#hashtag`, and a setext underline
- **THEN** ATX levels SHALL be produced, closing hashes stripped, `#hashtag` SHALL NOT be a heading, and setext SHALL map `=` to `h1` and `-` to `h2`

#### Scenario: [Contract] Paragraphs and breaks

- **WHEN** consecutive lines, doubled trailing spaces, and a trailing backslash appear
- **THEN** lines SHALL join in one paragraph with soft newlines preserved and `<br>` for hard breaks

#### Scenario: [Contract] Code blocks

- **WHEN** fenced blocks with info words and indented blocks appear
- **THEN** both SHALL produce `pre` and `code` markup with the language class when present

#### Scenario: [Contract] Lists and containers

- **WHEN** bullet and ordered lists, nested blockquotes, and containers holding lists or code appear
- **THEN** nesting SHALL follow the container rules, ordered `start` SHALL appear when needed, and lazy lines SHALL join the open paragraph

#### Scenario: [Contract] Breaks, HTML blocks, and references

- **WHEN** thematic breaks, HTML blocks, component tags, and link reference definitions appear
- **THEN** breaks SHALL produce `hr`, HTML and component tags SHALL pass through to their end conditions, and definitions SHALL produce no output

#### Scenario: [Contract] GFM tables and task lists

- **WHEN** a table with delimiters and mismatched rows, plus `[ ]` and `[x]` items appear
- **THEN** table markup SHALL follow GFM cell rules and task items SHALL begin with the static checkbox input

### Requirement: Inline Markdown shall convert to HTML per CommonMark and GFM inlines [REQ-TMPL-034]

- **Boundary**: `contract`

Inline parsing SHALL use delimiter runs for emphasis, strong, strikethrough, code spans, escapes, entities, links, images, and autolinks. Inline destinations SHALL require allowed schemes; autolinks SHALL deny only `javascript:`, `data:`, and `vbscript:`.

| Form | Result |
| --- | --- |
| emphasis or strong | `em`, `strong` |
| code span | literal `code` |
| links and images | resolved `a`, `img` |
| autolink | trimmed link |

#### Scenario: [Contract] Emphasis forms

- **WHEN** `*em*`, `**strong**`, `***both***`, nested emphasis, and `foo_bar_baz` appear
- **THEN** `em` and `strong` SHALL be produced per the delimiter rules and intraword underscores SHALL remain literal

#### Scenario: [Contract] Code spans, escapes, and entities

- **WHEN** variable-length code spans, `\*`, `&copy;`, and numeric references appear
- **THEN** code content SHALL stay literal and escaped while escapes and entities SHALL resolve outside code

#### Scenario: [Contract] Links and images

- **WHEN** inline, reference, image, and titled destinations appear
- **THEN** `a` and `img` elements SHALL carry the resolved destinations, titles, and normalized labels

#### Scenario: [Contract] Autolinks and scheme policy

- **WHEN** angle autolinks, extended autolinks, and a disallowed inline scheme appear
- **THEN** autolinks SHALL link with trimmed punctuation, other valid schemes SHALL link, and disallowed forms SHALL render as literal text

### Requirement: Markdown rendering shall return a reactive element tree [REQ-TMPL-035]

- **Boundary**: `api`

`render_markdown(source, context)` SHALL return reactive elements. One result SHALL be returned directly; many SHALL be returned as one fragment with no extra wrapper. Interpolation SHALL bind reactively, and component tags in Markdown HTML SHALL resolve as components.

#### Scenario: [API] Single root with interpolation

- **WHEN** `render_markdown("# Hello {{ name }}", {"name": "World"})` is called
- **THEN** an `h1` element containing `Hello World` SHALL be returned

#### Scenario: [API] Multiple roots as fragment

- **WHEN** multi-block Markdown is rendered, directly or inside a wrapper element
- **THEN** a fragment with all roots SHALL be returned and SHALL render with no extra wrapper node

#### Scenario: [API] Markdown interpolation and components

- **WHEN** `## {{ title }}` uses a signal, or `<user-card title="Hello" />` appears
- **THEN** the heading text SHALL update reactively and the component tag SHALL resolve through the component store

### Requirement: Markdown list-body loops shall merge into one list element [REQ-TMPL-036]

- **Boundary**: `contract`

A Markdown loop whose body lines are list items SHALL render as one merged list element. Any other Markdown loop body SHALL use the standard reactive iteration path. Detection SHALL use the same list-item grammar as block parsing, including `+` and task markers.

#### Scenario: [Contract] List body merged

- **WHEN** a `{% for %}` body consists of `-`, `+`, or ordered item lines
- **THEN** one list element with merged item children SHALL be produced

#### Scenario: [Contract] Non-list body uses standard iteration

- **WHEN** the body consists of headings, paragraphs, or HTML blocks with a reactive conditional
- **THEN** the standard reactive path SHALL be used and the conditional SHALL update reactively

### Requirement: Heading identifiers shall be opt-in slugs [REQ-TMPL-037]

- **Boundary**: `api`

`render_markdown(..., heading_ids=True)` SHALL add a slug `id` to every heading. Slugs SHALL lowercase Unicode text, replace whitespace runs with `-`, remove characters that are not alphanumeric or `-`, keep existing ids reserved, and suffix duplicates in document order. The default SHALL add no `id`.

#### Scenario: [API] Ids injected when enabled

- **WHEN** `render_markdown("# Getting Started", heading_ids=True)` is called
- **THEN** the `h1` SHALL have `id="getting-started"`

#### Scenario: [API] Default unchanged

- **WHEN** the same source is rendered without options
- **THEN** the heading SHALL have no `id` attribute

#### Scenario: [API] Duplicates and non-ASCII text

- **WHEN** two identical headings and a CJK heading render with `heading_ids=True`
- **THEN** ids SHALL be the base slug, the `-2` suffix form, and the CJK-retaining slug respectively

### Requirement: Code block components shall be opt-in replacements [REQ-TMPL-038]

- **Boundary**: `api`

With `code_blocks=True`, each fenced block SHALL be replaced by a code-block component receiving the literal code text and language. The default SHALL render plain `pre` and `code` markup. Code content SHALL remain literal with no interpolation or directive processing.

#### Scenario: [API] Fenced code replaced

- **WHEN** a python fenced block renders with `code_blocks=True`
- **THEN** a code-block component with `lang="python"` and the literal text SHALL replace the `pre` subtree

#### Scenario: [API] Default plain markup

- **WHEN** the same document renders without options
- **THEN** a plain `pre` and `code` subtree SHALL be produced

#### Scenario: [API] Code content stays literal

- **WHEN** fenced content contains `{{ name }}` and `code_blocks=True`
- **THEN** the component SHALL receive the text verbatim with no interpolation

### Requirement: Copyable code blocks shall require code block replacement [REQ-TMPL-039]

- **Boundary**: `api`

`copyable_code_blocks=True` alongside `code_blocks=True` SHALL mark each replaced code-block component as copyable. Copyable alone SHALL NOT replace any block.

#### Scenario: [API] Copyable replacement

- **WHEN** a fenced block renders with `code_blocks=True, copyable_code_blocks=True`
- **THEN** the replacement component SHALL carry copyable enabled with the same literal text and language

#### Scenario: [API] Copyable alone inert

- **WHEN** a fenced block renders with only `copyable_code_blocks=True`
- **THEN** plain `pre` and `code` markup SHALL be produced unchanged

### Requirement: Class maps shall merge classes into matched elements [REQ-TMPL-040]

- **Boundary**: `api`

The `classes` option SHALL merge the mapped class string into every element whose tag is a key, additively with existing classes. Without the option no classes SHALL be injected.

#### Scenario: [API] Mapped and existing classes merged

- **WHEN** a table renders with `classes={"table": "doc-table"}`, and a language code element is also mapped
- **THEN** each matched element SHALL carry both any existing classes and the mapped classes

#### Scenario: [API] Default no injection

- **WHEN** Markdown renders without `classes`
- **THEN** elements SHALL carry only parser-emitted classes

### Requirement: Directive-only paragraphs shall be unwrapped [REQ-TMPL-041]

- **Boundary**: `contract`

Markdown intermediate paragraphs containing only one directive SHALL have their paragraph wrapper removed before template binding. A paragraph with sibling text beside directives SHALL keep its wrapper.

#### Scenario: [Contract] Directive paragraph unwrapped

- **WHEN** intermediate output is `<p>{% for item in items %}</p>`
- **THEN** bare `{% for item in items %}` SHALL reach binding

#### Scenario: [Contract] Paragraph with text kept

- **WHEN** intermediate output is `<p>{% if x %}visible text{% endif %}</p>`
- **THEN** the paragraph SHALL NOT be stripped

### Requirement: Merged list loops shall update fields without block rebuilds [REQ-TMPL-042]

- **Boundary**: `contract`

A merged Markdown list loop SHALL render one list element. Changing a field inside an item SHALL update only that text. Changing the collection SHALL rebuild the merged block.

#### Scenario: [Contract] Ordered merge

- **WHEN** an ordered Markdown loop body renders
- **THEN** one ordered list with merged items SHALL be produced

#### Scenario: [Contract] Field update without rebuild

- **WHEN** `{{ item.name }}` reads a signal field and that signal changes
- **THEN** only the corresponding text SHALL update and the block SHALL NOT rebuild

### Requirement: Loop-variable renaming shall isolate each iteration [REQ-TMPL-043]

- **Boundary**: `contract`

Each iteration SHALL bind its loop variables (including tuple unpacking) under isolated generated keys scoped to template expressions only. Prose outside expressions SHALL NOT be renamed.

#### Scenario: [Contract] Per-iteration isolation

- **WHEN** items render `- {{ item.name }}` for two items
- **THEN** each item text SHALL come from its own iteration value

#### Scenario: [Contract] Prose unchanged and tuple unpacking

- **WHEN** prose contains the word item outside expressions, and `{% for k, v in my_dict %}` renders pairs
- **THEN** prose SHALL be unchanged and both `k` and `v` SHALL resolve per iteration

### Requirement: Nested and conditional list bodies shall expand per item [REQ-TMPL-044]

- **Boundary**: `contract`

Nested loops inside a Markdown list body SHALL expand recursively with composite isolation. Conditionals inside SHALL evaluate statically per item during expansion and re-evaluate on collection change. Reactive per-item conditionals SHALL use the HTML-block form with standard iteration and switching.

#### Scenario: [Contract] Nested loops expanded

- **WHEN** a list-body loop contains an inner loop
- **THEN** the inner body SHALL expand per outer and inner item with isolated values

#### Scenario: [Contract] Static per-item conditional

- **WHEN** a list body contains `{% if item.active %}- {{ item.name }}{% endif %}` and the collection changes
- **THEN** falsy items SHALL be omitted, shown items SHALL render, and the result SHALL re-evaluate on collection change

#### Scenario: [Contract] HTML escape hatch

- **WHEN** reactive list-item conditionals are needed
- **THEN** the HTML form using `ul`, loop, and conditional SHALL update reactively per item

### Requirement: Generated loop keys shall use a reserved prefix [REQ-TMPL-045]

- **Boundary**: `contract`

All framework-generated per-iteration context keys SHALL use the reserved `__wmdf_` prefix. User keys with that prefix MAY collide with generated keys and be overwritten.

#### Scenario: [Contract] Reserved prefix collision

- **WHEN** a user context key begins with the reserved prefix for a bound iteration
- **THEN** the generated value SHALL win for that iteration key

### Requirement: Merged list loops shall re-render on collection change [REQ-TMPL-046]

- **Boundary**: `contract`

When the iterable is reactive, appending or removing items SHALL re-render the merged block after the change, with after-rendering hooks deferred until re-render completes. A plain iterable SHALL remain a static snapshot.

#### Scenario: [Contract] Collection change rebuilds

- **WHEN** a reactive list gains an item in a merged Markdown loop
- **THEN** the single list SHALL contain the new item and hooks SHALL run after the rebuild

#### Scenario: [Contract] Static iterable snapshot

- **WHEN** a plain list backs a merged Markdown loop
- **THEN** no rebuild SHALL occur and the rendered items SHALL remain the initial snapshot

### Requirement: Colon attributes on HTML elements shall be restricted and validated [REQ-TMPL-047]

- **Boundary**: `api`

Only `:ref` and `:bind` SHALL be recognized on HTML elements; others SHALL raise naming the attribute. `:ref` SHALL require `DomNodeRef`, `:bind` a writable signal, else an error naming variable and type. Interpolation in either SHALL be rejected; components SHALL keep colon props.

| Attribute | Valid | Invalid |
| --- | --- | --- |
| `:ref` | `DomNodeRef` | error with type |
| `:bind` | writable signal | error with type |
| other colon name | none | error with name |

#### Scenario: [API] Unknown colon attribute rejected

- **WHEN** `<div :class="cls">` is rendered
- **THEN** `WebComPyException` SHALL name `:class` and suggest `class="{{ cls }}"`

#### Scenario: [API] Ref and bind type validation

- **WHEN** `:ref` receives a string, and `:bind` receives a plain string
- **THEN** each SHALL raise `WebComPyException` naming the variable and observed type `str`

#### Scenario: [API] Valid bind behavior

- **WHEN** `<input :bind="text">` uses a writable signal
- **THEN** the element SHALL behave as two-way bound, and interpolation inside `:bind` SHALL raise `WebComPyException`

#### Scenario: [API] Component tags unaffected

- **WHEN** `<user-card :count="n">` is rendered
- **THEN** the attribute SHALL bind as a dynamic prop with no error

### Requirement: Malformed HTML shall raise descriptive errors [REQ-TMPL-048]

- **Boundary**: `api`

Mismatched closing tags, unclosed elements at end of input, and stray closing tags SHALL raise `WebComPyException`. Messages SHALL name the offending tag and, for mismatches, the expected open tag.

#### Scenario: [API] Mismatched closing tag

- **WHEN** `<div><b>bold</div></b>` is rendered
- **THEN** `WebComPyException` SHALL state `</div>` was encountered while `<b>` was open

#### Scenario: [API] Unclosed element at end

- **WHEN** `<div><p>hi` ends without closing tags
- **THEN** `WebComPyException` SHALL list the unclosed tags

#### Scenario: [API] Stray closing tag

- **WHEN** `<div>text</span></div>` is rendered
- **THEN** `WebComPyException` SHALL name the stray `</span>`

### Requirement: Binding failures shall raise descriptive template errors [REQ-TMPL-049]

- **Boundary**: `api`

Template-originated binding failures SHALL raise `WebComPyException` naming the variable or expression. Hole failures SHALL be reported at compile time; condition and iteration failures SHALL be reported at bind time. A non-iterable loop target SHALL name the variable and its type.

#### Scenario: [API] Invalid condition expression

- **WHEN** `{% if a >> > b %}` is rendered
- **THEN** `WebComPyException` SHALL be raised at bind time naming the expression and parse failure

#### Scenario: [API] Non-iterable loop target

- **WHEN** `{% for item in items %}` resolves `items` to `None` or `5`
- **THEN** `WebComPyException` SHALL name `items` and its observed type

#### Scenario: [API] Unsupported hole construct

- **WHEN** `<p>{{ [x for x in items] }}</p>` is rendered
- **THEN** `WebComPyException` SHALL be raised at compile time stating comprehensions are not supported

### Requirement: Event modifiers shall be rejected [REQ-TMPL-050]

- **Boundary**: `api`

An `@event` name carrying a modifier suffix such as `.stop` or `.enter` SHALL raise `WebComPyException` at bind time naming the attribute and stating modifiers are not supported.

#### Scenario: [API] Modifier rejected

- **WHEN** `<button @click.stop="handler">` is rendered
- **THEN** `WebComPyException` SHALL name `@click.stop` and state modifiers are not supported

### Requirement: Compiled forms shall be distinguished by parser identity [REQ-TMPL-051]

- **Boundary**: `contract`

Compiled forms SHALL be keyed by both normalized source and parser identity, so a custom parse function and the default parser SHALL never share an entry for the same source.

#### Scenario: [Contract] Custom parser does not collide

- **WHEN** one source is compiled with the default parser, then with a counting custom parse function
- **THEN** the custom function SHALL be invoked and SHALL NOT receive the default compiled form

### Requirement: Markdown code content shall be protected from template processing [REQ-TMPL-052]

- **Boundary**: `contract`

Fenced code blocks and inline code spans from Markdown SHALL NOT undergo hole or directive processing during binding. Template-like text inside SHALL render literally.

#### Scenario: [Contract] Fenced code protected

- **WHEN** a fenced block containing `{{ x }}` or `{% if y %}text{% endif %}` renders with `x` bound
- **THEN** the literal syntax SHALL appear in the code element and the bound value SHALL NOT appear

#### Scenario: [Contract] Inline code span protected

- **WHEN** a paragraph contains a code span holding `{{ x }}`
- **THEN** the code element SHALL contain the literal `{{ x }}`

### Requirement: Inline nesting shall be order-independent and marker-free [REQ-TMPL-053]

- **Boundary**: `contract`

Inline processing SHALL nest earlier elements inside later ones in any order. Internal marker text SHALL never appear in output, and user text resembling a marker SHALL be preserved literally.

#### Scenario: [Contract] Nested emphasis and strikethrough

- **WHEN** `*a **b** c*` and `~~a **b** c~~` are rendered
- **THEN** outputs SHALL be `<em>a <strong>b</strong> c</em>` and `<del>a <strong>b</strong> c</del>` with no marker text

#### Scenario: [Contract] Marker-like user text preserved

- **WHEN** source text resembles an internal marker beside real markup
- **THEN** the user text SHALL remain literal and only genuine markup SHALL convert

### Requirement: Markdown link schemes shall be restricted [REQ-TMPL-054]

- **Boundary**: `contract`

Inline link and image destinations SHALL emit elements only for `http:`, `https:`, `mailto:`, relative, and fragment URLs. Any other scheme SHALL produce plain text with no link or image element.

#### Scenario: [Contract] JavaScript URL neutralized

- **WHEN** `[click](javascript:alert(1))` is rendered
- **THEN** no anchor with a `javascript:` href SHALL be emitted and `click` SHALL be plain text

#### Scenario: [Contract] Allowed schemes unaffected

- **WHEN** `https:`, `http:`, `mailto:`, relative, and fragment links render
- **THEN** each SHALL render as a normal anchor element

### Requirement: Markdown lists shall be lossless and marker-consistent [REQ-TMPL-055]

- **Boundary**: `contract`

The `+` marker SHALL form unordered lists like loop detection. Multi-line items SHALL join with one space; ordered lists SHALL keep a non-1 start. Spaced rules SHALL be recognized before lists.

| Input | Output |
| --- | --- |
| `+` lines | unordered items |
| continuation line | space-joined text |
| `3.` start | `start="3"` |
| `* * *` line | horizontal rule |

#### Scenario: [Contract] Plus-marker lists everywhere

- **WHEN** `+ one` lines render directly and in a Markdown loop body
- **THEN** both SHALL produce one unordered list with merged items

#### Scenario: [Contract] Continuation, start, and spaced rule

- **WHEN** a continued item, a `3.` start, and `* * *` appear in one document
- **THEN** the item SHALL be space-joined, `start="3"` SHALL appear, and the rule SHALL be a horizontal break

### Requirement: Expression limitations shall reject unsupported constructs [REQ-TMPL-056]

- **Boundary**: `api`

Beyond the safe subset, Jinja2 tests such as `is defined`, the `~` concatenation operator, and user filter registration SHALL be unsupported. Template method calls MAY mutate state because templates are developer-authored.

#### Scenario: [API] Unsupported forms raise

- **WHEN** `{{ x ~ y }}` or `{{ x is defined }}` is rendered
- **THEN** `WebComPyException` SHALL be raised instead of silent output

### Requirement: Iteration limitations shall follow the value-iteration contract [REQ-TMPL-057]

- **Boundary**: `api`

One-variable dict iteration SHALL bind values. Two-variable unpacking SHALL apply only to dict iterables. Loop `{% else %}`, `break`, `continue`, and unpacking over a list of tuples SHALL NOT be supported.

#### Scenario: [API] Dict value iteration

- **WHEN** `{% for v in my_dict %}` runs over a dict or reactive dict
- **THEN** `v` SHALL bind each value in iteration order

#### Scenario: [API] For-else unsupported

- **WHEN** `{% else %}` appears inside a `{% for %}` block
- **THEN** the structure SHALL be rejected as malformed rather than treated as an empty-iteration branch

### Requirement: Scoped CSS limitations shall be observable in parsed output [REQ-TMPL-058]

- **Boundary**: `api`

Selectors `:root`, `html`, and `body` SHALL be emitted scoped and therefore match nothing; app-level styles SHALL be used instead. Duplicate selectors, properties, and at-rule keys SHALL be last-wins. Statement at-rules SHALL be dropped. Keyframe names SHALL be global across components.
| Input | Parsed outcome |
| --- | --- |
| `:root` rule | scoped key matching no element |
| duplicate selector | last block wins |
| `@import` statement | dropped |

#### Scenario: [API] Root rule inert

- **WHEN** `:root { --x: 1; }` is parsed as scoped CSS
- **THEN** the emitted key SHALL be the scoped form matching nothing

#### Scenario: [API] Duplicates and statement at-rules

- **WHEN** one source repeats a selector and contains `@import`
- **THEN** only the last block SHALL remain and the import SHALL be absent

### Requirement: HTML parsing limitations shall be observable in output [REQ-TMPL-059]

- **Boundary**: `contract`

SVG and MathML case SHALL be lowercased without namespaces; use raw HTML or the element API. Dedent SHALL affect indented `pre` content. Entity-decoded braces SHALL become holes; raw blocks stay literal. `{# #}` in raw-HTML blocks SHALL be stripped; code stays protected.

| Input | Outcome |
| --- | --- |
| `<svg viewBox>` | `viewbox` attribute |
| entity-encoded braces | live hole |
| comment in raw HTML | stripped span |

#### Scenario: [Contract] SVG case lowered

- **WHEN** `<svg viewBox="0 0 1 1">` is rendered
- **THEN** the attribute SHALL be `viewbox`

#### Scenario: [Contract] Entity-decoded hole and raw remedy

- **WHEN** `&#123;&#123; x &#125;&#125;` renders with `x` bound
- **THEN** the decoded hole SHALL interpolate, and raw-block form SHALL render literal braces

#### Scenario: [Contract] Raw-HTML comment stripped

- **WHEN** a Markdown raw-HTML block contains `{# ... #}`
- **THEN** the span SHALL be stripped during binding

### Requirement: Signal reads inside called functions shall register dependencies [REQ-TMPL-060]

- **Boundary**: `api`

An interpolation SHALL be reactive when any signal is read during its evaluation, including reads inside a called function. An expression reading no signal SHALL remain statically bound.

#### Scenario: [API] Function-call reads reactive

- **WHEN** `{{ t("nav.home") }}` calls a function reading a locale signal, then the signal changes
- **THEN** the text SHALL update to the new message without manual refresh

#### Scenario: [API] Signal-free call static

- **WHEN** `{{ compute() }}` calls a function reading no signal
- **THEN** the interpolation SHALL remain statically bound with no computed wrapper

### Requirement: Markdown segment caching shall apply only to the built-in parser [REQ-TMPL-061]

- **Boundary**: `contract`

Plain Markdown segments rendered by the exact built-in parser SHALL use a bounded least-recently-used cache keyed by segment text including stripped directive paragraphs. Subclassed and custom parsers SHALL bypass the cache on every call. Clearing caches SHALL evict both compiled templates and Markdown segments.

#### Scenario: [Contract] Built-in parser reuses segments

- **WHEN** the same Markdown renders twice with the built-in parser, then caches clear
- **THEN** trees SHALL be identical, the parser SHALL render once before clearing, and clearing SHALL evict the entry

#### Scenario: [Contract] Custom parser bypasses

- **WHEN** a custom parser port renders identical Markdown twice
- **THEN** its render method SHALL run on every call with no stale reuse

### Requirement: Static subtrees shall render identically to ordinary binding [REQ-TMPL-062]

- **Boundary**: `contract`

Purely static non-component subtrees SHALL equal ordinary binding in tree, HTML, and text, including single-text, empty, and later children access. A registered component descendant SHALL disable collapsing. Boundary and foreign constructs SHALL keep browser semantics and namespaces.

| Kind | Outcome |
| --- | --- |
| static, single-text, empty | identical output |
| component descendant | component invoked |
| table, `pre`, foreign | browser-consistent |


#### Scenario: [Contract] Nested static parity

- **WHEN** `<p>Hello <strong>world</strong> and <code>x</code></p>` binds with no matching components
- **THEN** the tree, HTML, and later children SHALL equal ordinary binding element by element

#### Scenario: [Contract] Single-text and empty parity

- **WHEN** `<p>Plain text</p>` and `<hr>` or `<div class="spacer"></div>` bind
- **THEN** HTML and `textContent` SHALL match ordinary binding exactly

#### Scenario: [Contract] Component descendant disables collapsing

- **WHEN** `<div><badge>New</badge></div>` binds with `Badge` registered
- **THEN** the `Badge` component SHALL be invoked

#### Scenario: [Contract] Boundary constructs keep browser semantics

- **WHEN** a table with bare rows, a `pre` with leading newline, and `<svg>` or `<math>` subtrees bind
- **THEN** implicit table structure, newline handling, and namespaces SHALL match browser parsing for server and client rendering

## REMOVED Requirements

### Requirement: Template engine shall parse HTML strings into Element trees

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-001` in this delta.

### Requirement: Template engine shall handle void elements and self-closing tags

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-002` in this delta.

### Requirement: Template engine shall handle boolean attributes

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-003` in this delta.

### Requirement: Template engine shall skip HTML comments

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-004` in this delta.

### Requirement: Template engine shall reject CDATA content elements

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-005` in this delta.

### Requirement: Template engine shall support variable interpolation in text content

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-006` in this delta.

### Requirement: Template engine shall resolve non-HTML tags as components via ComponentStore

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-007` in this delta.

### Requirement: Component tags shall support static and dynamic props

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-008` in this delta.

### Requirement: Component body shall be passed as default slot

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-009` in this delta.

### Requirement: Template engine shall support variable interpolation in attribute values

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-010` in this delta.

### Requirement: Template expression language shall evaluate a safe Python expression subset

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-011 and REQ-TMPL-012` in this delta.

### Requirement: Template expressions shall support Jinja2-style filters

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-013` in this delta.

### Requirement: Signal-referencing expressions shall re-evaluate reactively via implicit Computed

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-014 and REQ-TMPL-060` in this delta.

### Requirement: Template engine shall support {# #} comments

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-015` in this delta.

### Requirement: Template engine shall support {% raw %} blocks for literal output

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-016` in this delta.

### Requirement: Template engine shall support event handler binding

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-017 and REQ-TMPL-050` in this delta.

### Requirement: Template engine shall support DomNodeRef binding

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-018 and REQ-TMPL-047` in this delta.

### Requirement: Template engine shall accept locals() as context

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-019` in this delta.

### Requirement: Template engine shall cache compiled Template ASTs

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-020 and REQ-TMPL-051` in this delta.

### Requirement: Template engine shall apply textwrap.dedent

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-021` in this delta.

### Requirement: Template engine shall treat unknown tags leniently

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-022` in this delta.

### Requirement: FragmentElement shall render multiple children transparently without a DOM wrapper

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-023` in this delta.

### Requirement: Template engine shall support conditional rendering via {% if %} blocks

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-024` in this delta.

### Requirement: Template engine shall support list iteration via {% for %} blocks

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-025` in this delta.

### Requirement: `{% for %}` loops shall expose loop metadata

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-026` in this delta.

### Requirement: Loop metadata shadowing shall follow innermost-wins semantics

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-027` in this delta.

### Requirement: Template engine shall reject unsupported Jinja2 directives

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-028` in this delta.

### Requirement: Template engine shall reject unknown directives

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-029` in this delta.

### Requirement: CSS text shall be parsed into scoped style dict structure

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-030` in this delta.

### Requirement: CSS text templates shall support {{ }} variable interpolation

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-031` in this delta.

### Requirement: css_text and css_text_template shall be exported from webcompy.template

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-032` in this delta.

### Requirement: DefaultMarkdownParser shall convert Markdown to HTML

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-033 and REQ-TMPL-034` in this delta.

### Requirement: render_markdown shall produce reactive Element trees from Markdown

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-035 and REQ-TMPL-036` in this delta.

### Requirement: render_markdown shall support opt-in heading id injection

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-037` in this delta.

### Requirement: render_markdown shall support opt-in code block highlighting

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-038 and REQ-TMPL-039` in this delta.

### Requirement: render_markdown shall support opt-in class map injection

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-040` in this delta.

### Requirement: {% %} directives shall not be wrapped in paragraph tags

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-041` in this delta.

### Requirement: MarkdownForElement shall merge for-loop list bodies into a single block element

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-042` in this delta.

### Requirement: Markdown for-expansion shall use expression-scoped loop-variable renaming

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-043` in this delta.

### Requirement: List-body detection shall route for-loops to MarkdownForElement or repeat()

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-036` in this delta.

### Requirement: Nested for-loops and if-in-for shall be handled in list-body for

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-044` in this delta.

### Requirement: __wmdf_ prefix shall be reserved for framework-generated context keys

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-045` in this delta.

### Requirement: MarkdownForElement shall re-render on collection change with lifecycle hooks deferred

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-046` in this delta.

### Requirement: Template engine shall validate colon-prefixed attributes on HTML elements

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-047` in this delta.

### Requirement: Template engine shall reject malformed HTML with descriptive errors

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-048` in this delta.

### Requirement: Template engine shall provide descriptive errors for unsupported expressions and invalid iterables

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-049` in this delta.

### Requirement: Template engine shall reject event handler attributes with modifiers

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-050` in this delta.

### Requirement: Template AST cache shall distinguish parse functions

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-051` in this delta.

### Requirement: Markdown code blocks and code spans shall be protected from template processing

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-052` in this delta.

### Requirement: Markdown inline tokenization shall be order-independent and spoof-resistant

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-053` in this delta.

### Requirement: Markdown links and images shall restrict URL schemes

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-054` in this delta.

### Requirement: Markdown list handling shall be consistent and lossless

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-055` in this delta.

### Requirement: Template expression language limitations shall be documented

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-056` in this delta.

### Requirement: For-loop semantics limitations shall be documented

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-057` in this delta.

### Requirement: Scoped-CSS limitations shall be documented

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-058` in this delta.

### Requirement: HTML parsing limitations shall be documented

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-059` in this delta.

### Requirement: Interpolation shall register signal reads made inside called functions

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-060` in this delta.

### Requirement: DefaultMarkdownParser segment rendering shall use a bounded LRU cache

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-061` in this delta.

### Requirement: Compile-time static template subtrees shall bind to hybrid static-subtree Elements

**Reason**: Refreshed in place with a Boundary declaration, a REQ-TMPL ID, verified current behavior, and observable wording replacing internal names.

**Migration**: See ADDED `REQ-TMPL-062` in this delta.
