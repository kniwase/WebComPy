## MODIFIED Requirements

### Requirement: Rich reactive and static class composition [REQ-HTMLDSL-005]

- **Boundary**: `end-user`

`webcompy.elements` SHALL export `ClassValue` in `__all__`. `cls` SHALL accept `str`, `CssClass`, `SignalBase[str]`, recursive `list`/`tuple` of `ClassValue`, `dict` mapping tokens to `bool`/`SignalBase[bool]`, `None`, or `False`. `None`, `False` (by identity), and blanks SHALL be omitted; tokens split on whitespace, deduplicate first-seen, and register `CssClass` rules in `RenderContext`. Static inputs fold once; reactive ones update DOM `class`.

#### Scenario: [EndUser] Reactive dictionary and list classes update the DOM on signal changes

- **WHEN** `active = Signal(False)` and `div(cls=["card primary", [CardStyles.accent, None, False, ""], "card"])` and `div(cls={"btn": True, "is-active": active})` render and `active.value` becomes `True`
- **THEN** `ClassValue` SHALL be exported in `webcompy.elements.__all__`, `CardStyles.accent` SHALL register in `RenderContext`, the first element SHALL render `f"card primary {CardStyles.accent}"` with zero signal edges, and the second SHALL update from `"btn"` to `"btn is-active"`
