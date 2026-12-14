# Spec Delta

## ADDED Requirements

### Requirement: Probe battery shall verify PyScript Blob Object URLs and File.slice chunked reading

`tests/browser/probes/` SHALL include a probe test verifying inside a real PyScript Chromium environment that `BrowserBlobUrlPort` creates a fetchable `blob:` URL from binary `bytes` (and `b""`), that `revoke_object_url` invalidates subsequent fetches of that URL, and that `_BrowserLocalFile.read_chunks()` reads a multi-chunk `js.File.new(...)` instance via `File.slice().arrayBuffer()` with byte-exact fidelity.

#### Scenario: In-browser probe validates Blob URL lifecycle and File.slice streaming
- **WHEN** the browser probe suite runs via `scripts/run-browser-tests.sh --probes`
- **THEN** the Blob URL creation/fetch/revocation and `LocalFile.read_chunks()` probes SHALL pass with zero console errors
