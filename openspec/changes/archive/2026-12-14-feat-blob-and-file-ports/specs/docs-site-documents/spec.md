# Spec Delta

## ADDED Requirements

### Requirement: Documentation and worker_matplotlib demo shall showcase zero-Base64 use_blob_url and download_bytes

`docs_app/static/_demos/worker_matplotlib/app.py` SHALL render the worker-produced PNG `bytes` via `use_blob_url` without Base64 encoding and SHALL expose a PNG download button using `download_bytes`. `docs_app/` SHALL document `webcompy.files` (`LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) with valid absolute internal cross-links and synchronized API reference / `llms.txt` entries.

#### Scenario: worker_matplotlib renders a blob: image URL and triggers PNG download
- **WHEN** the `/documents/examples/worker-matplotlib` demo renders a chart in the browser
- **THEN** the chart `<img>` `src` attribute SHALL start with `"blob:"` rather than `"data:image/png;base64,"` and clicking the download action SHALL invoke `download_bytes` with a `.png` filename
