# Spec Delta

## REMOVED Requirements

### Requirement: The workspace shall contain all published packages
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: Core package shall have zero external dependencies
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: Server package shall depend on core and httpx
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: CLI package shall depend on core, server, and web server dependencies
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: Testing package shall depend on core, server, starlette, and beautifulsoup4
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: Each package shall have distinct public API boundaries
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: Core shall provide extras for installing other packages
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: webcompy-data package SHALL depend strictly on webcompy core and the Python standard library
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.

### Requirement: webcompy-data-server package SHALL depend only on lockstep core, server, and data packages with an optional arrow extra
**Reason**: Converted to `package-topology-invariants` (`INV-PKGTOP-*`) absorbing `meta-package-extras`.
**Migration**: Dependency sets are corrected to verified project files (server includes starlette and nest-asyncio2); legacy browser-loading prose replaced with Direct Pyodide host-manifest wording.
