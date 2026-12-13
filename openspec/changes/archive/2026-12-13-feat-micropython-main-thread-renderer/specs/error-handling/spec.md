# Spec Delta

## ADDED Requirements

### Requirement: Main-thread MicroPython DOM and security gate errors shall survive without VM corruption and report dom_err

In the hybrid MicroPython main-thread renderer (`webcompy._mpy_renderer`), JavaScript exceptions thrown during DOM/history operations and violations caught by the DOM Security Gatekeeper SHALL be trapped before crossing the MicroPython WASM NLR stack, converted into structured Python `JsError` / `SecurityPolicyError` values, and reported asynchronously to the Pyodide App Worker as `{"type": "dom_err", "batch_id": ..., "op_index": ..., "op": ..., "name": ..., "message": ...}` messages without aborting remaining valid operations in the batch or corrupting subsequent MicroPython event-loop execution.

#### Scenario: Invalid DOM selector or security-rejected op emits dom_err while keeping the app interactive
- **WHEN** a JSONL patch batch triggers a main-thread DOM `JsError` or `SecurityError`
- **THEN** the MicroPython renderer SHALL emit `dom_err` for the failed operation index, complete remaining valid operations in the batch, and continue dispatching subsequent user events and patches normally
