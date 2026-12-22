# Spec Delta

## REMOVED Requirements

### Requirement: WebComPyAppConfig shall contain only browser-relevant settings
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: WebComPyServerConfig shall contain ASGI server settings
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: WebComPyApp.run shall use selector from config
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: WebComPyApp.__init__ shall not accept profile or hydrate parameters
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: SSR/SSG generated HTML shall use selector from config
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: Library usage shall not require server-only imports
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: Config separation is structurally enforced by separate packages
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: WorkerBuildConfig shall configure per-worker dependencies and external packages in webcompy_cli.config
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.

### Requirement: WebComPyBuildConfig shall contain build-time settings
**Reason**: Absorbed into `app-config`, `project-config`, and `app` before retirement.
**Migration**: See the corresponding absorbed ADDED requirements in the `app-config` (`REQ-CONFIG-*`), `project-config` (`REQ-PROJCFG-*`), and `app` (`REQ-APP-*`) deltas of this change; structural import isolation is governed by `package-topology-invariants` and `architecture-invariants`.
