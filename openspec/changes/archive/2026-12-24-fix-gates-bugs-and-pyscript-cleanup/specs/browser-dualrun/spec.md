## MODIFIED Requirements

### Requirement: Dual-run sweep shall execute the eligible subset in both interpreters and emit a bucketed diff [REQ-BDUALRUN-002]

- **Boundary**: `contract`

The sweep SHALL run the eligible subset under CPython and in the browser harness with per-test isolation, collect the same outcome shape from both sides, and diff them into `both-pass`, `CPython-only-fail`, `Browser-only-fail`, and `both-fail` buckets. The artifact SHALL record counts, buckets, `cpython_map`, `browser_map`, and duration, defaulting to informational.

#### Scenario: [Contract] Both-pass bucket collects unanimous passes

- **WHEN** every eligible test passes in both interpreters
- **THEN** the `both-pass` bucket SHALL contain all test ids and the other buckets SHALL be empty

#### Scenario: [Contract] Browser-only failure is surfaced with evidence

- **WHEN** a test passes under CPython but fails in the browser runtime
- **THEN** the `Browser-only-fail` bucket SHALL contain that test id with its browser traceback and CPython outcome recorded

#### Scenario: [Contract] Fixture miss buckets as browser-only failure

- **WHEN** a dual-run test requests a fixture absent from the in-page registry
- **THEN** the harness SHALL return a failure naming the fixture and the diff SHALL bucket it as `Browser-only-fail`
