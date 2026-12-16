# Spec Delta

## ADDED Requirements

### Requirement: FileInput and FileDropzone shall ship as two-layer headless and themed pairs with tokenized styles

`FileInput` and `FileDropzone` (along with `FileInputProps` and `FileDropzoneProps`) SHALL be importable from `webcompy.ui.headless` (`headless-file-input`, `headless-file-dropzone`), `webcompy.ui.components` (`webcompy-file-input`, `webcompy-file-dropzone`), and `webcompy.ui` (re-exporting the themed variants lazily via PEP 562). Themed variants SHALL carry zero behavior logic, append user `class_name` and part class props after framework defaults, consume semantic design tokens inside `@layer components` in `primitives.css` with WCAG 2.1 AA contrast in light and dark themes, and suppress decorative transitions under `prefers-reduced-motion: reduce`.

#### Scenario: Three import paths resolve headless and themed file controls
- **WHEN** `FileDropzone` and `FileInput` are imported from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`
- **THEN** `webcompy.ui.headless` SHALL yield the headless components and both `webcompy.ui.components` and `webcompy.ui` SHALL yield the themed components
