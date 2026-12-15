# Spec Delta

## ADDED Requirements

### Requirement: webcompy.files and top-level file/blob helpers shall load lazily via PEP 562

`webcompy/__init__.py` SHALL expose the `files` submodule in `_SUBMODULES` and lazily re-export `LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, and `download_text` via `_LAZY_ATTRS` and `__all__` so importing `webcompy` does not import `webcompy.files` until one of those attributes is accessed.

#### Scenario: Importing webcompy leaves webcompy.files unloaded until accessed
- **WHEN** `import webcompy` runs in a fresh Python process
- **THEN** `"webcompy.files"` SHALL NOT be present in `sys.modules` until `webcompy.files` or one of its re-exported symbols (such as `webcompy.use_blob_url`) is accessed
