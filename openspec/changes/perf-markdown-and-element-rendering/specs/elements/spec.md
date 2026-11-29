# Spec Delta

## ADDED Requirements

### Requirement: Element child initialization and belonging-component lookup shall avoid quadratic traversal

Appending a child element in `ElementWithChildren._append_child()` SHALL determine whether existing children exist in $O(1)$ (rather than summing `_node_count` across all existing children on every append), and `ElementBase._init_children()` SHALL clear prior children bounded by `len(self._children)` rather than cumulative DOM node count. Additionally, `ElementAbstract._get_belonging_component()` MAY memoize its resolved component id on the element, provided any memoized cache on an element and its cached descendants is invalidated whenever `_parent` changes so dynamically re-parented trees (such as `FragmentElement` attachment or staged route swaps) always resolve their current owning component.

#### Scenario: Appending many sibling children scales linearly without full child-count resummation
- **WHEN** 2,000 child elements are appended sequentially to a container via `_append_child()`
- **THEN** `_node_idx` values SHALL increment cumulatively matching `_children[-1]._node_idx + _children[-1]._node_count` without traversing earlier siblings on each append

#### Scenario: Replacing children in _init_children succeeds when dynamic children have non-unit node counts
- **WHEN** an element holds dynamic children whose `_node_count` is `0` or greater than `1` and `_init_children(new_children)` replaces them
- **THEN** all prior entries in `_children` SHALL be popped cleanly without `IndexError` or leftover child elements

#### Scenario: Re-parenting invalidates memoized belonging-component resolution
- **GIVEN** an element tree whose `_get_belonging_component()` was previously resolved under parent component A (or unmounted `""`)
- **WHEN** the subtree is re-parented under parent component B via `_parent` assignment
- **THEN** `_get_belonging_component()` SHALL return B's component id rather than a stale cached id
