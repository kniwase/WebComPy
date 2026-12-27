# browser-dualrun: skip
from __future__ import annotations

import pathlib
import re
import subprocess
from typing import Any

import pytest
import yaml


def _root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[2]


def _runner_script() -> pathlib.Path:
    return _root() / "scripts" / "run-e2e-tests.sh"


def _ci_workflow() -> pathlib.Path:
    return _root() / ".github" / "workflows" / "ci.yml"


def _label_reeval_workflow() -> pathlib.Path:
    return _root() / ".github" / "workflows" / "protected-test-label-reeval.yml"


def _load_yaml(path: pathlib.Path) -> dict[Any, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _get_on_section(workflow: dict[Any, Any]) -> dict[str, Any]:
    on_section = workflow.get("on")
    if on_section is None:
        on_section = workflow.get(True)
    assert isinstance(on_section, dict)
    return on_section


def _run_dry_run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(_runner_script()), *args, "--dry-run"],
        cwd=_root(),
        capture_output=True,
        text=True,
        check=False,
    )


def _parse_task_line(line: str) -> dict[str, str]:
    match = re.fullmatch(
        r"task: group=(\S+) mode=(\S+) log=(\S+) pytest_extra=(.*) files=(.+)",
        line.strip(),
    )
    assert match is not None, f"Unexpected dry-run line: {line!r}"
    return {
        "group": match.group(1),
        "mode": match.group(2),
        "log": match.group(3),
        "pytest_extra": match.group(4),
        "files": match.group(5),
    }


def _runner_docs_documents_files() -> list[str]:
    text = _runner_script().read_text(encoding="utf-8")
    match = re.search(r'\["docs-documents"\]="([^"]+)"', text)
    assert match is not None
    return match.group(1).split()


def test_run_e2e_sharding_partitions_docs_documents_disjointly() -> None:
    full_proc = _run_dry_run("docs-documents", "--serving-mode=static")
    assert full_proc.returncode == 0, full_proc.stderr
    full_task = _parse_task_line(full_proc.stdout.strip())
    full_files = full_task["files"].split()
    assert len(full_files) == 43

    shard1_proc = _run_dry_run("docs-documents", "--serving-mode=static", "--shard=1/2")
    shard2_proc = _run_dry_run("docs-documents", "--serving-mode=static", "--shard=2/2")
    assert shard1_proc.returncode == 0, shard1_proc.stderr
    assert shard2_proc.returncode == 0, shard2_proc.stderr

    shard1_files = _parse_task_line(shard1_proc.stdout.strip())["files"].split()
    shard2_files = _parse_task_line(shard2_proc.stdout.strip())["files"].split()
    assert len(shard1_files) == 22
    assert len(shard2_files) == 21
    assert set(shard1_files).isdisjoint(set(shard2_files))
    assert set(shard1_files) | set(shard2_files) == set(full_files)


@pytest.mark.parametrize(
    "extra_args",
    [
        ("--shard=0/2",),
        ("--shard=3/2",),
        ("--shard=abc",),
        ("--shard=1/2", "--file", "e2e/docs/test_api_reference.py"),
    ],
)
def test_run_e2e_invalid_shard_exits_nonzero(extra_args: tuple[str, ...]) -> None:
    args = extra_args if "--file" in extra_args else ("docs-documents", *extra_args)
    proc = _run_dry_run(*args)
    assert proc.returncode != 0


def test_run_e2e_log_suffix_and_last_failed_flags() -> None:
    ok_proc = _run_dry_run(
        "docs-documents",
        "--serving-mode=static",
        "--log-suffix=-attempt-2",
        "--last-failed",
    )
    assert ok_proc.returncode == 0, ok_proc.stderr
    task = _parse_task_line(ok_proc.stdout.strip())
    assert task["log"].endswith("e2e-docs-documents-static-attempt-2.log")
    assert task["pytest_extra"] == "--lf --lfnf=all"

    bad_proc = _run_dry_run("docs-documents", "--serving-mode=static", "--log-suffix=../bad")
    assert bad_proc.returncode != 0


def test_run_e2e_empty_shard_exits_nonzero_and_zero_padded_shard_works() -> None:
    empty_proc = _run_dry_run("docs-data", "--serving-mode=static", "--shard=2/2")
    assert empty_proc.returncode != 0
    assert "selected 0 files" in empty_proc.stderr

    padded_proc = _run_dry_run("docs-documents", "--serving-mode=static", "--shard=01/02")
    assert padded_proc.returncode == 0, padded_proc.stderr
    task = _parse_task_line(padded_proc.stdout.strip())
    assert len(task["files"].split()) == 22


def test_run_e2e_print_failure_summary_includes_short_summary(tmp_path: pathlib.Path) -> None:
    script_text = _runner_script().read_text(encoding="utf-8")
    match = re.search(r"(_print_failure_summary\(\) \{.*?\n\})", script_text, flags=re.DOTALL)
    assert match is not None

    log_file = tmp_path / "sample.log"
    filler = [f"aria snapshot line {idx}" for idx in range(60)]
    log_file.write_text(
        "\n".join(
            [
                "=== short test summary info ===",
                "FAILED e2e/docs/test_api_reference.py::test_example - AssertionError",
                "FAILED e2e/docs/test_advanced_integration.py::test_toc - TimeoutError",
                *filler,
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    proc = subprocess.run(
        ["bash", "-c", f'set -euo pipefail\n{match.group(1)}\n_print_failure_summary "{log_file}"'],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Short test summary:" in proc.stdout
    assert "FAILED e2e/docs/test_api_reference.py::test_example" in proc.stdout
    assert "FAILED e2e/docs/test_advanced_integration.py::test_toc" in proc.stdout
    assert "Last 20 lines of log:" in proc.stdout
    assert "aria snapshot line 59" in proc.stdout


def test_ci_workflow_removes_label_reeval_bypass_and_scopes_docs_e2e() -> None:
    raw = _ci_workflow().read_text(encoding="utf-8")
    workflow = _load_yaml(_ci_workflow())

    pr_types = _get_on_section(workflow)["pull_request"]["types"]
    assert "labeled" not in pr_types
    assert "unlabeled" not in pr_types
    assert "is-label-only-reeval" not in raw
    assert "IS_LABEL_REEVAL" not in raw

    jobs = workflow["jobs"]
    detect_outputs = jobs["detect-scope"]["outputs"]
    assert "has-docs-e2e-changes" in detect_outputs
    assert "has-docs-e2e-changes" in jobs["generate"]["if"]
    assert "has-docs-e2e-changes" in jobs["docs-e2e"]["if"]
    assert "has-e2e-changes" in jobs["lint"]["if"]

    guard_steps = [
        step for step in jobs["openspec"]["steps"] if step.get("name") == "Protected-test edit approval guard"
    ]
    assert len(guard_steps) == 1
    assert "gh api" in guard_steps[0]["run"]
    assert "PROTECTION_LABELS=" in guard_steps[0]["run"]


def test_ci_workflow_docs_e2e_matrix_sharding_and_retry_invariants() -> None:
    expected_docs_groups = {
        "docs-home",
        "docs-documents",
        "docs-demos",
        "docs-matplotlib",
        "docs-fetch",
        "docs-data",
    }
    workflow = _load_yaml(_ci_workflow())
    jobs = workflow["jobs"]

    docs_e2e = jobs["docs-e2e"]
    assert docs_e2e["timeout-minutes"] >= 30
    includes = docs_e2e["strategy"]["matrix"]["include"]

    group_names = {entry["group"]["name"] for entry in includes}
    assert group_names == expected_docs_groups

    artifact_pairs: set[tuple[str, str]] = set()
    docs_doc_shards: dict[str, set[str]] = {"prod": set(), "static": set()}
    runner_files = _runner_docs_documents_files()
    for entry in includes:
        name = entry["group"]["name"]
        mode = entry["serving_mode"]
        suffix = entry.get("artifact_suffix", "")
        key = (f"e2e-server-log-{name}-{mode}{suffix}", f"ci-e2e-log-{name}-{mode}{suffix}")
        assert key not in artifact_pairs
        artifact_pairs.add(key)
        if name == "docs-documents":
            docs_doc_shards[mode].add(entry["shard"])
            assert entry["group"]["files"].split() == runner_files

    assert docs_doc_shards == {"prod": {"1/2", "2/2"}, "static": {"1/2", "2/2"}}

    for job_name in ("e2e-matrix", "docs-e2e"):
        run_steps = [step for step in jobs[job_name]["steps"] if step.get("name") == "Run E2E tests"]
        assert len(run_steps) == 1
        script = run_steps[0]["run"]
        assert "tee -a ci-e2e-results.log" in script
        assert "--log-suffix=-attempt-$i" in script
        assert "--last-failed" in script


def test_protected_test_label_reeval_workflow_invariants() -> None:
    workflow = _load_yaml(_label_reeval_workflow())
    pr_trigger = _get_on_section(workflow)["pull_request"]
    assert set(pr_trigger["types"]) == {"labeled", "unlabeled"}
    assert workflow["permissions"] == {}

    job = workflow["jobs"]["guard-reeval"]
    assert "approved-protected-test-edit" in job["if"]
    assert job["permissions"] == {
        "contents": "read",
        "pull-requests": "write",
        "actions": "write",
    }

    combined_run = "\n".join(step.get("run", "") for step in job["steps"])
    guard_step = next(step for step in job["steps"] if step.get("id") == "guard")
    assert "EVENT_ACTION" not in guard_step.get("env", {})
    assert "--paginate --slurp" in combined_run
    assert "add | [.[] | select(" in combined_run
    assert "scripts/check_protected_tests.py --guard" in combined_run
    assert 'if [ "$BAD_JOBS" = "openspec" ]; then' in combined_run
    assert "rerun-failed-jobs" in combined_run
    assert "gh pr review" in combined_run
