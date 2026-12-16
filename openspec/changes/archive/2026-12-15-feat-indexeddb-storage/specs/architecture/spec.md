# Spec Delta

## ADDED Requirements

### Requirement: IndexedDB storage symbols shall re-export lazily from webcompy top level

`webcompy.storage` SHALL export `IndexedDBState`, `StorageQuotaError`, `get_indexed_db_port`, and `use_indexed_db`, and `webcompy/__init__.py` SHALL lazily re-export all four names via PEP 562 `_LAZY_ATTRS` and `__all__`.

#### Scenario: Top-level lazy access resolves use_indexed_db on demand
- **WHEN** `from webcompy import use_indexed_db, StorageQuotaError` is executed
- **THEN** `use_indexed_db` and `StorageQuotaError` SHALL resolve identically to `webcompy.storage.use_indexed_db` and `webcompy.ports.StorageQuotaError`
