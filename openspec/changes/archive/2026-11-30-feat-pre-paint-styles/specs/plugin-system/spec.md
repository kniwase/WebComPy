# Spec Delta

## MODIFIED Requirements

### Requirement: Plugin initialization shall be integrated into the application bootstrap

`WebComPyApp` SHALL create a `PluginManager` and initialize plugins during its startup sequence, before the root component is created.

#### Scenario: Plugin initialization during app bootstrap
- **WHEN** `WebComPyApp.__init__()` is called with `config=AppConfig(plugins=[...])`
- **THEN** a `PluginManager` SHALL be created
- **AND** `PluginManager.discover()` SHALL be called with the plugin paths
- **AND** `PluginManager.init_all()` SHALL be called after DI scope setup and before `AppDocumentRoot` creation

#### Scenario: Plugin scripts in generated HTML
- **WHEN** `generate_html()` is called on an app with plugins
- **THEN** `PluginManager.scripts` SHALL be collected and routed to the pre-paint `<head>` slot (for `pre_paint=True`), `scripts_head` (for `in_head=True` and `pre_paint=False`), and `scripts_body` (for `in_head=False` and `pre_paint=False`)
- **AND** conditional scripts SHALL be rendered as wrapper `<script>` tags

#### Scenario: Pre-paint plugin scripts execute before stylesheet links
- **WHEN** a plugin returns `PluginScript(attrs={}, script="applyCustomState()", pre_paint=True)` from `get_scripts()`
- **THEN** `generate_html()` SHALL emit the plugin script in `<head>` after dynamic `<style>` elements and before `<link rel="stylesheet">` tags
