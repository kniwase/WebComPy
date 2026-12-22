# Spec Delta

## REMOVED Requirements

### Requirement: Each component's scoped CSS SHALL be injected as a separate `<style>` element
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Scoped CSS injection SHALL be idempotent using data-webcompy-cid
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Scoped CSS SHALL be reconciled on every render
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: SSG SHALL pre-resolve all lazy routes before per-route generation
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Every component generator SHALL be registered in every render context's component store
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Scoped style collection for prerendered HTML SHALL run after rendering completes
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: AppDocumentRoot SHALL expose scoped_styles as a cid-to-CSS dict
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: The *[hidden] utility rule SHALL remain in a dedicated element
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Scoped CSS output SHALL be verifiable via create_test_asgi_app
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Incrementally injected static scoped CSS shall support `:host`
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.

### Requirement: Incremental scoped CSS shall retain cid-based component isolation
**Reason**: Merged into `reactive-scoped-style` and retired.
**Migration**: See the corresponding absorbed ADDED requirements at the end of the `reactive-scoped-style` delta (`REQ-SCOPEDCSS-*`) of this change; layer ordering is governed by `css-architecture-invariants`.
