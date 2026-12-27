## MODIFIED Requirements

### Requirement: Rich reactive and static class composition [REQ-HTMLDSL-005]

- **Boundary**: `end-user`

`cls` SHALL accept `str`, `CssClass`, `SignalBase[str]`, recursive `list`/`tuple` of `ClassValue`, `dict` mapping tokens to `bool`/`SignalBase[bool]`, `None`, or `False`. `None`, `False` (by identity), and blanks SHALL be omitted (omitting empty `class`); tokens split on whitespace and deduplicate first-seen. Static inputs fold once with zero signal edges; reactive ones update the DOM `class` attribute.

#### Scenario: [EndUser] Reactive dictionary and list classes update the DOM on signal changes

- **WHEN** `active = Signal(False)` and `div(cls=["card primary", [CardStyles.accent, None, False, ""], "card"])`, `div(cls=[None, False, ""])`, and `div(cls={"btn": True, "is-active": active})` render and `active.value` becomes `True`
- **THEN** the first element SHALL render `f"card primary {CardStyles.accent}"` with zero signal edges, the second SHALL omit `class`, and the third SHALL update from `"btn"` to `"btn is-active"`
