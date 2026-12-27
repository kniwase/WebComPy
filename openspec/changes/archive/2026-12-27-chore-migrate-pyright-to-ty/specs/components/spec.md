## MODIFIED Requirements

### Requirement: Component invocation overloads shall preserve static props typing [REQ-COMP-037]

- **Boundary**: `api`

The public type signature of `ComponentGenerator` calls SHALL keep the positional `props: PropsType` overload statically checked, provide a zero-argument overload, and provide a keyword overload whose props are dynamically typed while `slots` and `key` remain typed. Adding the keyword overload SHALL NOT relax type checking of existing positional calls.

#### Scenario: [API] Positional TypedDict props keep their static checks

- **WHEN** a static type checker evaluates `Card({"title": "A"})` and `Card({"title": 1})` for a component declared with a `TypedDict` props type requiring `title: str`
- **THEN** the static type checker SHALL accept the first call and report a type error on the second
