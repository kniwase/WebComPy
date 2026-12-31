## MODIFIED Requirements

### Requirement: Dropdown menu button pattern verification [TEST-UIOVERLAY-004]

- **Traces**: `REQ-UIOVERLAY-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; trigger/menu ARIA, propagation stop, closed-trigger arrows + `tabindex="-1"`, proxy-equal focus, disabled skip, list-style reset
- **Pass-Criteria**: SHALL hold: ARIA/`data-state` match, click stops propagation, closed-trigger arrows open and focus edges (`tabindex="-1"`), proxy-equal nodes advance/activate, disabled skipped, menu sets `list-style: none; margin: 0`.

#### Scenario: Traced requirement 004 holds

- **WHEN** a Dropdown with trigger and item slots (one disabled) receives closed-trigger `ArrowDown`/`ArrowUp`, opens by trigger click, receives Arrow/Home/End/Escape/Enter/Space keydowns (including with a distinct equal active-element wrapper), and the themed stylesheet is inspected
- **THEN** attribute values, `tabindex`, slot placement, document-listener call count, fake active elements, activation counts, close counts, and stylesheet declarations SHALL match expectations exactly

### Requirement: Toast imperative queue verification [TEST-UIOVERLAY-006]

- **Traces**: `REQ-UIOVERLAY-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; push record fields/order, live-region/role attributes, dismiss text `"\u00d7"`, flex layout CSS rule, hidden-before-removal transition
- **Pass-Criteria**: SHALL hold: push appends records in order, host uses `aria-live="polite"` with variant roles, items show `data-state="visible"`, dismiss text equals `"\u00d7"`, toast CSS uses flex spacing, dismiss hides before removal.

#### Scenario: Traced requirement 006 holds

- **WHEN** a component pushes info and error toasts through the returned push function, renders the host, dismisses one toast through leave completion, and inspects the themed stylesheet
- **THEN** tuple shape, record fields and order, live-region and role attributes, dismiss glyph, flex layout declarations, data-state values, and queue contents SHALL match expectations exactly at each step
