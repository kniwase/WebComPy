# Spec Delta

## REMOVED Requirements

### Requirement: RenderContext shall be an abstract base class
**Reason**: Merged into `render-context` and retired.
**Migration**: See the corresponding absorbed ADDED requirements in the `render-context` delta (`REQ-CTX-*`) of this change; permanent context mechanics are in `render-context-invariants` (`INV-CTX-*`), including the documented module-level fallback known issue.

### Requirement: BrowserRenderContext shall provision Browser*Port instances
**Reason**: Merged into `render-context` and retired.
**Migration**: See the corresponding absorbed ADDED requirements in the `render-context` delta (`REQ-CTX-*`) of this change; permanent context mechanics are in `render-context-invariants` (`INV-CTX-*`), including the documented module-level fallback known issue.

### Requirement: ServerRenderContext shall be provided by webcompy-server
**Reason**: Merged into `render-context` and retired.
**Migration**: See the corresponding absorbed ADDED requirements in the `render-context` delta (`REQ-CTX-*`) of this change; permanent context mechanics are in `render-context-invariants` (`INV-CTX-*`), including the documented module-level fallback known issue.

### Requirement: WebComPyApp shall accept an injectable RenderContext class
**Reason**: Merged into `render-context` and retired.
**Migration**: See the corresponding absorbed ADDED requirements in the `render-context` delta (`REQ-CTX-*`) of this change; permanent context mechanics are in `render-context-invariants` (`INV-CTX-*`), including the documented module-level fallback known issue.

### Requirement: webcompy-server shall provide a configure_server_context helper
**Reason**: Merged into `render-context` and retired.
**Migration**: See the corresponding absorbed ADDED requirements in the `render-context` delta (`REQ-CTX-*`) of this change; permanent context mechanics are in `render-context-invariants` (`INV-CTX-*`), including the documented module-level fallback known issue.
