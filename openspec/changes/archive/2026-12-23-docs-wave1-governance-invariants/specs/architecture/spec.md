# Spec Delta

## REMOVED Requirements

### Requirement: The framework shall operate in two environments from a single codebase
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Browser API access shall be gated by environment detection
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: The application entry point shall connect all subsystems
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Global singletons shall be replaced by per-app or DI-provided values
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Multiple WebComPy applications shall coexist without interference
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: The project structure shall be discoverable by convention
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: The CLI shall provide three distinct workflows
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Python packages shall be delivered to the browser via wheels
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Hydration shall connect reactive bindings to pre-rendered content
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Type hints shall be provided for browser APIs
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: The CLI shall provide a prebuild workflow for production SSR, hybrid, and edge deployments
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: Top-level webcompy package imports shall resolve lazily via PEP 562
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: webcompy.files and top-level file/blob helpers shall load lazily via PEP 562
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.

### Requirement: IndexedDB storage symbols shall re-export lazily from webcompy top level
**Reason**: Converted to `architecture-invariants` (`INV-ARCH-*`).
**Migration**: Permanent dual-environment, isolation, delivery, hydration, typing, prebuild, and lazy-import constraints are preserved as invariants; implementation symbols moved to `Scope:` lines.
