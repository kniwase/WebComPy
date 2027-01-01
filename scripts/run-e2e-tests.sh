#!/usr/bin/env bash
# Run WebComPy E2E tests locally using the same groups and commands as CI.
#
# Usage:
#   scripts/run-e2e-tests.sh                          # all groups (core + docs), both prod & static
#   scripts/run-e2e-tests.sh bootstrap-static         # single group, both modes
#   scripts/run-e2e-tests.sh components interaction   # multiple groups
#   scripts/run-e2e-tests.sh --serving-mode=static    # all groups, static mode only
#   scripts/run-e2e-tests.sh docs-home --serving-mode=static
#   scripts/run-e2e-tests.sh --file e2e/core/test_overlay.py --serving-mode=static  # single file via canonical path
#   scripts/run-e2e-tests.sh --include-cdn            # include CDN-dependent groups/tests (runtime-local, standalone, @pytest.mark.cdn)
#   scripts/run-e2e-tests.sh --console-level=error   # only show console errors in output
#   scripts/run-e2e-tests.sh --console-file-level=info # save error+warning+info to file
#   scripts/run-e2e-tests.sh --parallel               # run groups in parallel (bounded, safe to always enable)
#   scripts/run-e2e-tests.sh docs-documents --serving-mode=static --shard=1/2
#   scripts/run-e2e-tests.sh docs-documents --serving-mode=static --last-failed --log-suffix=-attempt-2
#
# In --parallel mode at most half of the available CPUs (minimum 1) run
# concurrently, so the machine is not overwhelmed by the full matrix. Set
# WEBCOMPY_E2E_MAX_PARALLEL to override the concurrency limit explicitly.
#
# Prerequisites:
#   uv sync --all-groups
#   uv run playwright install chromium
#
# The script mirrors the CI matrix defined in .github/workflows/ci.yml.
# When you add, rename, or remove E2E test files, update the group definitions
# below AND the CI matrix in .github/workflows/ci.yml.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

CORPUS_DIR="$ROOT_DIR/.tmp/e2e-test-corpus"
mkdir -p "$CORPUS_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[0;33m'
NC='\033[0m'

# Group definitions — must match .github/workflows/ci.yml e2e-matrix
declare -A E2E_GROUPS=(
  ["bootstrap-static"]="e2e/core/test_bootstrap.py e2e/core/test_static_site.py e2e/core/test_signal_value_transfer.py e2e/core/test_loading_screen.py e2e/core/test_profiling.py"
  ["components"]="e2e/core/test_client_only.py e2e/core/test_component.py e2e/core/test_custom_element.py e2e/core/test_lifecycle.py e2e/core/test_scoped_style.py e2e/core/test_teleport.py e2e/core/test_overlay.py e2e/core/test_disclosure.py"
  ["reactive-lists"]="e2e/core/test_reactive.py e2e/core/test_repeat.py e2e/core/test_keyed_repeat.py e2e/core/test_dict_repeat.py"
  ["dynamic-control"]="e2e/core/test_nested_dynamic.py e2e/core/test_switch.py e2e/core/test_suspense.py e2e/core/test_transition.py"
  ["router"]="e2e/core/test_router.py e2e/core/test_async_nav.py e2e/core/test_nested_routes.py e2e/core/test_route_guards.py e2e/core/test_scroll_restoration.py"
  ["interaction"]="e2e/core/test_event.py e2e/core/test_event_source.py e2e/core/test_event_source_post.py e2e/core/test_websocket.py e2e/core/test_rpc_ws.py e2e/core/test_rpc_stream.py e2e/core/test_rpc_mock.py e2e/core/test_di.py e2e/core/test_two_way_binding.py e2e/core/test_form_fields.py e2e/core/test_storage.py e2e/core/test_storage_tab_sync.py e2e/core/test_readonly_signal.py"
  ["ui-form-controls"]="e2e/core/test_ui_form_controls.py"
  ["ui-file-controls"]="e2e/core/test_ui_file_controls.py"
  ["bundled-deps"]="e2e/core/test_bundled_deps.py e2e/core/test_bundled_deps_browser.py"
  ["runtime-local"]="e2e/core/test_runtime_local.py"
  ["standalone"]="e2e/core/test_standalone.py"
  ["plugin-script"]="e2e/core/test_eruda.py"
  ["template"]="e2e/core/test_template.py e2e/core/test_template_components.py e2e/core/test_template_control_flow.py e2e/core/test_template_expressions.py e2e/core/test_markdown_for.py e2e/core/test_html_parser_parity.py"
  ["error-handling"]="e2e/core/test_error_handling.py"
  ["pwa"]="e2e/core/test_pwa.py"
  ["prebuild"]="e2e/core/test_prebuild.py"
  ["web-workers"]="e2e/core/test_web_workers.py"
  ["single-file"]="e2e/core/test_single_file.py"
  ["data-layer"]="e2e/core/test_data_layer_dual_mode.py"
)

# Groups scoped to a single serving mode (collection filtering in
# e2e/core/conftest.py deselects mode-mismatched tests; these groups
# additionally avoid whole-group no-op runs in the other mode).
declare -A GROUP_MODES=(
  ["single-file"]="static"
  ["runtime-local"]="static"
  ["standalone"]="static"
)

# Docs groups are static-only in CI, except docs-documents (prod + static)
declare -A DOCS_GROUPS=(
  ["docs-home"]="e2e/docs/test_home.py e2e/docs/test_examples_hello_world.py"
  ["docs-documents"]="e2e/docs/test_documents.py e2e/docs/test_hydration_preservation.py e2e/docs/test_what_is_webcompy.py e2e/docs/test_why_webcompy.py e2e/docs/test_installation.py e2e/docs/test_quickstart.py e2e/docs/test_project_structure.py e2e/docs/test_guides_tutorial.py e2e/docs/test_guides_flow_tutorial.py e2e/docs/test_basic_components.py e2e/docs/test_basic_template_html.py e2e/docs/test_basic_reactive_state.py e2e/docs/test_basic_elements_events.py e2e/docs/test_basic_reactive_view.py e2e/docs/test_basic_flow_ui.py e2e/docs/test_basic_markdown_documents.py e2e/docs/test_basic_routing.py e2e/docs/test_basic_forms.py e2e/docs/test_basic_http_async.py e2e/docs/test_basic_styling.py e2e/docs/test_basic_storage.py e2e/docs/test_basic_files_and_blobs.py e2e/docs/test_basic_error_handling.py e2e/docs/test_readonly_signal.py e2e/docs/test_signal_stream.py e2e/docs/test_event_source.py e2e/docs/test_websocket.py e2e/docs/test_typed_realtime.py e2e/docs/test_rpc_contracts.py e2e/docs/test_rpc.py e2e/docs/test_rpc_websocket.py e2e/docs/test_rpc_streaming.py e2e/docs/test_advanced_rendering.py e2e/docs/test_advanced_integration.py e2e/docs/test_data_guides.py e2e/docs/test_resource_transfer.py e2e/docs/test_pwa.py e2e/docs/test_web_workers.py e2e/docs/test_docs_app_pyodide_smoke.py e2e/docs/test_i18n.py e2e/docs/test_server_tooling.py e2e/docs/test_disclosure.py e2e/docs/test_migration_guide.py e2e/docs/test_api_reference.py e2e/docs/test_llms_txt.py"
  ["docs-demos"]="e2e/docs/test_examples_todo.py e2e/docs/test_examples_forms.py e2e/docs/test_examples_routing.py e2e/docs/test_examples_storage_sync.py e2e/docs/test_examples_transition.py e2e/docs/test_examples_teleport.py e2e/docs/test_examples_i18n_playground.py e2e/docs/test_demo_navigation.py"
  ["docs-matplotlib"]="e2e/docs/test_examples_matplotlib.py e2e/docs/test_examples_worker_matplotlib.py"
  ["docs-fetch"]="e2e/docs/test_examples_http_fetch.py e2e/docs/test_examples_fetch_middleware.py e2e/docs/test_examples_rpc_middleware.py e2e/docs/test_examples_web_workers.py"
  ["docs-data"]="e2e/docs/test_examples_local_sqlite_analytics.py"
)

SERVING_MODES=("prod" "static")
SELECTED_GROUPS=()
SERVING_MODE_FILTER=""
CONSOLE_LEVEL=""
CONSOLE_FILE_LEVEL=""
PARALLEL=0
INCLUDE_CDN=0
FILE_FILTER=""
SHARD_SPEC=""
SHARD_INDEX=0
SHARD_TOTAL=0
LAST_FAILED=0
LOG_SUFFIX=""
DRY_RUN=0
PYTEST_EXTRA_ARGS=()

_args=("$@")
_i=0
while [ $_i -lt ${#_args[@]} ]; do
  arg="${_args[$_i]}"
  if [[ "$arg" == --serving-mode=* ]]; then
    SERVING_MODE_FILTER="${arg#--serving-mode=}"
  elif [[ "$arg" == --console-level=* ]]; then
    CONSOLE_LEVEL="${arg#--console-level=}"
  elif [[ "$arg" == --console-file-level=* ]]; then
    CONSOLE_FILE_LEVEL="${arg#--console-file-level=}"
  elif [[ "$arg" == "--parallel" ]]; then
    PARALLEL=1
  elif [[ "$arg" == "--include-cdn" ]]; then
    INCLUDE_CDN=1
  elif [[ "$arg" == "--last-failed" ]]; then
    LAST_FAILED=1
  elif [[ "$arg" == "--dry-run" ]]; then
    DRY_RUN=1
  elif [[ "$arg" == --shard ]]; then
    if [ $((_i + 1)) -ge ${#_args[@]} ]; then
      echo "error: --shard requires a value in i/n format (e.g., --shard 1/2)" >&2
      exit 1
    fi
    _i=$((_i + 1))
    SHARD_SPEC="${_args[$_i]}"
  elif [[ "$arg" == --shard=* ]]; then
    SHARD_SPEC="${arg#--shard=}"
  elif [[ "$arg" == --log-suffix ]]; then
    if [ $((_i + 1)) -ge ${#_args[@]} ]; then
      echo "error: --log-suffix requires a value (e.g., --log-suffix -attempt-1)" >&2
      exit 1
    fi
    _i=$((_i + 1))
    LOG_SUFFIX="${_args[$_i]}"
  elif [[ "$arg" == --log-suffix=* ]]; then
    LOG_SUFFIX="${arg#--log-suffix=}"
  elif [[ "$arg" == --file ]]; then
    if [ $((_i + 1)) -ge ${#_args[@]} ]; then
      echo "error: --file requires a value. Use --file <path> (e.g., --file e2e/core/test_overlay.py)" >&2
      exit 1
    fi
    _i=$((_i + 1))
    FILE_FILTER="${_args[$_i]}"
    if [ -z "$FILE_FILTER" ]; then
      echo "error: --file requires a non-empty value" >&2
      exit 1
    fi
  elif [[ "$arg" == --file=* ]]; then
    FILE_FILTER="${arg#--file=}"
    if [ -z "$FILE_FILTER" ]; then
      echo "error: --file requires a non-empty value" >&2
      exit 1
    fi
  elif [[ "$arg" == "--help" ]] || [[ "$arg" == "-h" ]]; then
    echo "Usage: scripts/run-e2e-tests.sh [group...] [options]"
    echo ""
    echo "Options:"
    echo "  --serving-mode=prod|static    Run only the specified serving mode"
    echo "  --file <path>                 Run a single test file via the canonical path (e.g., --file e2e/core/test_overlay.py --serving-mode=static)"
    echo "  --shard=i/n                   Deterministically run shard i of n for each selected group (1 <= i <= n)"
    echo "  --last-failed                 Re-run only tests that failed in the previous pytest run (--lf --lfnf=all)"
    echo "  --log-suffix=<suffix>         Append <suffix> to log, console, and tmp directory names"
    echo "  --dry-run                     Print resolved tasks and exit without running pytest"
    echo "  --include-cdn                 Include E2E tests marked cdn (external CDN network access)"
    echo "  --console-level=off|error|warning|info|log|debug"
    echo "      Minimum console level to display in output (default: warning)"
    echo "  --console-file-level=off|error|warning|info|log|debug"
    echo "      Minimum console level to save to log files (default: debug)"
    echo "  --parallel                     Run groups in parallel (at most half the available CPUs, min 1; safe to always enable)"
    echo "                                 Override the concurrency limit with WEBCOMPY_E2E_MAX_PARALLEL"
    echo ""
    echo "Core E2E groups:"
    for name in "${!E2E_GROUPS[@]}"; do
      echo "  $name"
    done
    echo ""
    echo "Docs E2E groups (static-only in CI, except docs-documents which runs prod + static):"
    for name in "${!DOCS_GROUPS[@]}"; do
      echo "  $name"
    done
    echo ""
    echo "Without arguments, all groups run in both prod and static modes."
    exit 0
  else
    SELECTED_GROUPS+=("$arg")
  fi
  _i=$((_i + 1))
done

if [ -n "$FILE_FILTER" ] && [ ${#SELECTED_GROUPS[@]} -ne 0 ]; then
  echo "error: --file cannot be combined with group names" >&2
  exit 1
fi
if [ -n "$FILE_FILTER" ] && [ -n "$SHARD_SPEC" ]; then
  echo "error: --shard cannot be combined with --file" >&2
  exit 1
fi
if [ -n "$FILE_FILTER" ] && [ ! -f "$FILE_FILTER" ]; then
  echo "error: file not found: $FILE_FILTER" >&2
  exit 1
fi
if [ -n "$SHARD_SPEC" ]; then
  if [[ ! "$SHARD_SPEC" =~ ^([0-9]+)/([0-9]+)$ ]]; then
    echo "error: --shard must use positive integer i/n format (got '$SHARD_SPEC')" >&2
    exit 1
  fi
  SHARD_INDEX="$((10#${BASH_REMATCH[1]}))"
  SHARD_TOTAL="$((10#${BASH_REMATCH[2]}))"
  if [ "$SHARD_TOTAL" -lt 1 ] || [ "$SHARD_INDEX" -lt 1 ] || [ "$SHARD_INDEX" -gt "$SHARD_TOTAL" ]; then
    echo "error: --shard requires 1 <= i <= n (got '$SHARD_SPEC')" >&2
    exit 1
  fi
fi
if [ -n "$LOG_SUFFIX" ] && [[ ! "$LOG_SUFFIX" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "error: --log-suffix must match ^[A-Za-z0-9._-]+$ (got '$LOG_SUFFIX')" >&2
  exit 1
fi
if [ "$LAST_FAILED" -eq 1 ]; then
  PYTEST_EXTRA_ARGS=(--lf --lfnf=all)
fi

EXPLICIT_GROUPS=0
if [ ${#SELECTED_GROUPS[@]} -ne 0 ]; then
  EXPLICIT_GROUPS=1
fi
if [ ${#SELECTED_GROUPS[@]} -eq 0 ] && [ -z "$FILE_FILTER" ]; then
  for _g in "${!E2E_GROUPS[@]}"; do
    if [ "$INCLUDE_CDN" -eq 0 ] && [ "${WEBCOMPY_RUN_E2E_CDN:-0}" != "1" ] && { [ "$_g" = "runtime-local" ] || [ "$_g" = "standalone" ]; }; then
      continue
    fi
    SELECTED_GROUPS+=("$_g")
  done
  SELECTED_GROUPS+=("${!DOCS_GROUPS[@]}")
fi

# Concurrency limit for --parallel: at most half of the CPUs available to this
# process (minimum 1), honoring CPU affinity/cgroup limits via `nproc`.
# Override explicitly with WEBCOMPY_E2E_MAX_PARALLEL.
if [ -z "${WEBCOMPY_E2E_MAX_PARALLEL:-}" ]; then
  if command -v nproc >/dev/null 2>&1; then
    AVAIL_CPUS="$(nproc)"
  elif command -v getconf >/dev/null 2>&1; then
    AVAIL_CPUS="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 1)"
  else
    AVAIL_CPUS="1"
  fi
  MAX_PARALLEL=$((AVAIL_CPUS >= 2 ? AVAIL_CPUS / 2 : 1))
else
  MAX_PARALLEL="$WEBCOMPY_E2E_MAX_PARALLEL"
fi

case "$MAX_PARALLEL" in
  '' | *[!0-9]*)
    echo "error: WEBCOMPY_E2E_MAX_PARALLEL must be a positive integer, got '$MAX_PARALLEL'" >&2
    exit 1
    ;;
esac
if [ "$MAX_PARALLEL" -lt 1 ]; then
  MAX_PARALLEL=1
fi

_find_free_port() {
  python3 -c "import socket; s=socket.socket(); s.bind(('',0)); print(s.getsockname()[1]); s.close()"
}

_shard_files() {
  local raw_files="$1"
  local -a all_files=()
  local -a selected=()
  read -r -a all_files <<< "$raw_files"
  local idx=0
  for file in "${all_files[@]}"; do
    if [ $((idx % SHARD_TOTAL)) -eq $((SHARD_INDEX - 1)) ]; then
      selected+=("$file")
    fi
    idx=$((idx + 1))
  done
  if [ "${#selected[@]}" -eq 0 ]; then
    echo "error: shard $SHARD_SPEC selected 0 files from group" >&2
    exit 1
  fi
  printf '%s' "${selected[*]}"
}

_build_run_tasks() {
  local tasks=()
  if [ -n "$FILE_FILTER" ]; then
    local modes=("${SERVING_MODES[@]}")
    if [ -n "$SERVING_MODE_FILTER" ]; then
      if [[ ! " ${modes[*]} " =~ " ${SERVING_MODE_FILTER} " ]]; then
        printf '%s\n' "${tasks[@]}"
        return
      fi
      modes=("$SERVING_MODE_FILTER")
    fi
    for mode in "${modes[@]}"; do
      tasks+=("file|$mode|$FILE_FILTER")
    done
    printf '%s\n' "${tasks[@]}"
    return
  fi
  for group_name in "${SELECTED_GROUPS[@]}"; do
    local files=""
    if [[ "$group_name" == docs-* ]]; then
      files="${DOCS_GROUPS[$group_name]:-}"
      if [ -z "$files" ]; then
        echo -e "${RED}Unknown group: $group_name${NC}"
        echo "Available docs groups: ${!DOCS_GROUPS[*]}"
        exit 1
      fi
    else
      files="${E2E_GROUPS[$group_name]:-}"
      if [ -z "$files" ]; then
        echo -e "${RED}Unknown group: $group_name${NC}"
        echo "Available core groups: ${!E2E_GROUPS[*]}"
        exit 1
      fi
    fi

    if [ -n "$SHARD_SPEC" ]; then
      files="$(_shard_files "$files")" || exit 1
    fi

    local modes=("${SERVING_MODES[@]}")
    if [[ -n "${GROUP_MODES[$group_name]:-}" ]]; then
      modes=("${GROUP_MODES[$group_name]}")
    fi
    if [ -n "$SERVING_MODE_FILTER" ]; then
      if [[ ! " ${modes[*]} " =~ " ${SERVING_MODE_FILTER} " ]]; then
        continue
      fi
      modes=("$SERVING_MODE_FILTER")
    fi

    for mode in "${modes[@]}"; do
      tasks+=("$group_name|$mode|$files")
    done
  done

  printf '%s\n' "${tasks[@]}"
}

_print_console_logs() {
  local console_dir="$1"
  local level_name="${2:-warning}"
  local level_num=2
  case "$level_name" in
    off)    level_num=0 ;;
    error)  level_num=1 ;;
    warning) level_num=2 ;;
    info)   level_num=3 ;;
    log)    level_num=4 ;;
    debug)  level_num=5 ;;
  esac

  if [ "$level_num" -eq 0 ] || [ ! -d "$console_dir" ]; then
    return
  fi

  local found=0
  for logfile in "$console_dir"/console-*.log; do
    [ -f "$logfile" ] || continue
    while IFS= read -r line; do
      local msg_level_num=4
      if [[ "$line" == \[error\]* ]]; then
        msg_level_num=1
      elif [[ "$line" == \[warning\]* ]]; then
        msg_level_num=2
      elif [[ "$line" == \[info\]* ]]; then
        msg_level_num=3
      elif [[ "$line" == \[log\]* ]]; then
        msg_level_num=4
      elif [[ "$line" == \[debug\]* ]]; then
        msg_level_num=5
      fi
      if [ "$msg_level_num" -le "$level_num" ]; then
        if [ "$found" -eq 0 ]; then
          echo "       Console messages:"
          echo "       ---"
          found=1
        fi
        if [ "$msg_level_num" -le 1 ]; then
          echo -e "       ${RED}${line}${NC}"
        elif [ "$msg_level_num" -le 2 ]; then
          echo -e "       ${YELLOW}${line}${NC}"
        else
          echo "       $line"
        fi
      fi
    done < "$logfile"
  done
  if [ "$found" -eq 1 ]; then
    echo "       ---"
  fi
}

_print_failure_summary() {
  local log_file="$1"
  if [ -f "$log_file" ] && grep -q "short test summary info" "$log_file"; then
    echo "       Short test summary:"
    echo "       ---"
    awk '/=+ short test summary info =+/{f=1} f{print; if (++n>=40) exit}' "$log_file" | while IFS= read -r line; do
      echo "       $line"
    done
    echo "       ---"
  fi
  if [ -f "$log_file" ]; then
    echo "       Last 20 lines of log:"
    echo "       ---"
    tail -20 "$log_file" | while IFS= read -r line; do
      echo "       $line"
    done
    echo "       ---"
  fi
}

_run_single() {
  local group_name="$1"
  local mode="$2"
  local files="$3"

  local log_file="$CORPUS_DIR/e2e-$group_name-$mode${LOG_SUFFIX}.log"
  local console_dir="$CORPUS_DIR/console-$group_name-$mode${LOG_SUFFIX}"
  local task_tmp_dir="$CORPUS_DIR/tmp-$group_name-$mode${LOG_SUFFIX}"
  mkdir -p "$console_dir" "$task_tmp_dir"

  local env_console_file_level="${CONSOLE_FILE_LEVEL:-debug}"
  local env_console_stdout_level="${CONSOLE_LEVEL:-warning}"

  local port=""
  local env_extra=()

  if [[ "$mode" == "prod" ]]; then
    port=$(_find_free_port)
    if [[ "$group_name" == docs-* ]]; then
      env_extra+=("DOCS_E2E_PORT=$port")
    elif [[ "$group_name" == runtime-local ]]; then
      env_extra+=("RUNTIME_LOCAL_PORT=$port")
    else
      env_extra+=("E2E_PORT=$port")
    fi
  fi

  if [[ "$group_name" == docs-* ]]; then
    env_extra+=("DOCS_E2E_TMP_DIR=$task_tmp_dir")
    env_extra+=("DOCS_E2E_SERVER_LOG=$task_tmp_dir/server.log")
  elif [[ "$group_name" == runtime-local ]]; then
    env_extra+=("RUNTIME_LOCAL_TMP_DIR=$task_tmp_dir")
  elif [[ "$group_name" == standalone ]]; then
    env_extra+=("STANDALONE_TMP_DIR=$task_tmp_dir")
  else
    env_extra+=("E2E_TMP_DIR=$task_tmp_dir")
    env_extra+=("E2E_SERVER_LOG=$task_tmp_dir/server.log")
  fi

  local start_time=$(date +%s)

  local env_cmd=(env)
  env_cmd+=("WEBCOMPY_RUN_E2E=1")
  if [ "$INCLUDE_CDN" -eq 1 ] || { [ "$EXPLICIT_GROUPS" -eq 1 ] && { [[ "$group_name" == "runtime-local" ]] || [[ "$group_name" == "standalone" ]]; }; }; then
    env_cmd+=("WEBCOMPY_RUN_E2E_CDN=1")
  fi
  for e in "${env_extra[@]}"; do
    env_cmd+=("$e")
  done

  local rc=0
  "${env_cmd[@]}" CONSOLE_LOG_DIR="$console_dir" \
     CONSOLE_FILE_LEVEL="$env_console_file_level" \
     CONSOLE_STDOUT_LEVEL="$env_console_stdout_level" \
     uv run python -m pytest $files ${PYTEST_EXTRA_ARGS[@]+"${PYTEST_EXTRA_ARGS[@]}"} --tb=short --serving-mode="$mode" > "$log_file" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    local elapsed=$(($(date +%s) - start_time))
    echo -e "${GREEN}OK${NC}  $group_name ($mode)  ${elapsed}s${port:+  port=$port}"
    _print_console_logs "$console_dir" "$env_console_stdout_level"
    echo "0" > "$task_tmp_dir/.result"
  elif [ "$group_name" = "file" ] && [ -z "$SERVING_MODE_FILTER" ] && [ "$rc" -eq 5 ]; then
    local elapsed=$(($(date +%s) - start_time))
    echo -e "${YELLOW}SKIP${NC}  $group_name ($mode)  ${elapsed}s  (all tests deselected by collection filter)"
    echo "5" > "$task_tmp_dir/.result"
  else
    local elapsed=$(($(date +%s) - start_time))
    echo -e "${RED}FAIL${NC}  $group_name ($mode)  ${elapsed}s${port:+  port=$port}"
    _print_failure_summary "$log_file"
    _print_console_logs "$console_dir" "$env_console_stdout_level"
    echo "       Full test log: $log_file"
    echo "       Console logs: $console_dir/"
    echo "1" > "$task_tmp_dir/.result"
  fi
}

_run_single_bg() {
  local group_name="$1"
  local mode="$2"
  local files="$3"
  local log_file="$CORPUS_DIR/e2e-$group_name-$mode${LOG_SUFFIX}.log"
  local task_tmp_dir="$CORPUS_DIR/tmp-$group_name-$mode${LOG_SUFFIX}"
  mkdir -p "$task_tmp_dir"

  local port=""
  local env_args=()

  if [[ "$mode" == "prod" ]]; then
    port=$(_find_free_port)
    if [[ "$group_name" == docs-* ]]; then
      env_args+=("DOCS_E2E_PORT=$port")
    elif [[ "$group_name" == runtime-local ]]; then
      env_args+=("RUNTIME_LOCAL_PORT=$port")
    else
      env_args+=("E2E_PORT=$port")
    fi
  fi

  if [[ "$group_name" == docs-* ]]; then
    env_args+=("DOCS_E2E_TMP_DIR=$task_tmp_dir")
    env_args+=("DOCS_E2E_SERVER_LOG=$task_tmp_dir/server.log")
  elif [[ "$group_name" == runtime-local ]]; then
    env_args+=("RUNTIME_LOCAL_TMP_DIR=$task_tmp_dir")
  elif [[ "$group_name" == standalone ]]; then
    env_args+=("STANDALONE_TMP_DIR=$task_tmp_dir")
  else
    env_args+=("E2E_TMP_DIR=$task_tmp_dir")
    env_args+=("E2E_SERVER_LOG=$task_tmp_dir/server.log")
  fi

  local console_dir="$CORPUS_DIR/console-$group_name-$mode${LOG_SUFFIX}"
  mkdir -p "$console_dir"
  local env_console_file_level="${CONSOLE_FILE_LEVEL:-debug}"
  local env_console_stdout_level="${CONSOLE_LEVEL:-warning}"

  local env_cmd=(env)
  env_cmd+=("WEBCOMPY_RUN_E2E=1")
  if [ "$INCLUDE_CDN" -eq 1 ] || { [ "$EXPLICIT_GROUPS" -eq 1 ] && { [[ "$group_name" == "runtime-local" ]] || [[ "$group_name" == "standalone" ]]; }; }; then
    env_cmd+=("WEBCOMPY_RUN_E2E_CDN=1")
  fi
  for e in "${env_args[@]}"; do
    env_cmd+=("$e")
  done

  echo -e "${CYAN}━━━ $group_name ($mode) ━━━${NC}${port:+  port=$port} [background]"

  local rc=0
  "${env_cmd[@]}" CONSOLE_LOG_DIR="$console_dir" \
    CONSOLE_FILE_LEVEL="$env_console_file_level" \
    CONSOLE_STDOUT_LEVEL="$env_console_stdout_level" \
    uv run python -m pytest $files ${PYTEST_EXTRA_ARGS[@]+"${PYTEST_EXTRA_ARGS[@]}"} --tb=short --serving-mode="$mode" \
    > "$log_file" 2>&1 || rc=$?
  return "$rc"
}

RUN_TASKS="$(_build_run_tasks)"

if [ "$DRY_RUN" -eq 1 ]; then
  while IFS='|' read -r group_name mode files; do
    [ -n "$group_name" ] || continue
    log_file="$CORPUS_DIR/e2e-$group_name-$mode${LOG_SUFFIX}.log"
    echo "task: group=$group_name mode=$mode log=$log_file pytest_extra=${PYTEST_EXTRA_ARGS[*]:-} files=$files"
  done <<< "$RUN_TASKS"
  exit 0
fi

if [ "$PARALLEL" -eq 1 ]; then
  declare -a TASK_LIST=()
  declare -a PIDS=()
  declare -A PID_TASK=()

  while IFS='|' read -r group_name mode files; do
    [ -n "$group_name" ] || continue
    TASK_LIST+=("$group_name|$mode|$files")
  done <<< "$RUN_TASKS"

  PASSED=0
  SKIPPED=0
  FAILED=0
  declare -a FAILED_NAMES=()

  # Bounded worker pool: never run more than MAX_PARALLEL groups at once.
  # Reap finished jobs before launching the next ones so the machine is not
  # overwhelmed by the full matrix. Sleeping whenever a job is still running
  # (including during the final drain, when TASK_LIST is empty) lets the shell
  # process SIGCHLD and reap finished background jobs; without it a tight
  # builtin-only loop can spin forever on a completed (zombie) job.
  while [ "${#TASK_LIST[@]}" -gt 0 ] || [ "${#PIDS[@]}" -gt 0 ]; do
    while [ "${#PIDS[@]}" -lt "$MAX_PARALLEL" ] && [ "${#TASK_LIST[@]}" -gt 0 ]; do
      IFS='|' read -r group_name mode files <<< "${TASK_LIST[0]}"
      TASK_LIST=("${TASK_LIST[@]:1}")
      _run_single_bg "$group_name" "$mode" "$files" &
      pid=$!
      PIDS+=("$pid")
      PID_TASK["$pid"]="$group_name ($mode)"
    done

    NEW_PIDS=()
    for pid in "${PIDS[@]}"; do
      if kill -0 "$pid" 2>/dev/null; then
        NEW_PIDS+=("$pid")
      else
        wait_rc=0
        wait "$pid" || wait_rc=$?
        if [ "$wait_rc" -eq 0 ]; then
          ((PASSED++)) || true
        elif [[ "${PID_TASK[$pid]}" == file\ \(* ]] && [ -z "$SERVING_MODE_FILTER" ] && [ "$wait_rc" -eq 5 ]; then
          ((SKIPPED++)) || true
          echo -e "${YELLOW}SKIP${NC}  ${PID_TASK[$pid]}  (all tests deselected by collection filter)"
        else
          ((FAILED++)) || true
          FAILED_NAMES+=("${PID_TASK[$pid]}")
        fi
      fi
    done
    PIDS=("${NEW_PIDS[@]}")

    if [ "${#PIDS[@]}" -gt 0 ]; then
      sleep 1
    fi
  done

  echo ""
  echo "──────────────────────────────────────────────"
  echo -e "Total: ${GREEN}$PASSED passed${NC}, ${YELLOW}$SKIPPED skipped${NC}, ${RED}$FAILED failed${NC}"
  if [ ${#FAILED_NAMES[@]} -gt 0 ]; then
    echo "Failures:"
    for name in "${FAILED_NAMES[@]}"; do
      echo "  - $name"
      log_name="${name% (*}"
      log_mode="${name#* (}"
      log_mode="${log_mode%)}"
      log_file="$CORPUS_DIR/e2e-$log_name-$log_mode${LOG_SUFFIX}.log"
      _print_failure_summary "$log_file"
    done
  fi
  echo "Logs saved to: $CORPUS_DIR"
  echo "──────────────────────────────────────────────"

  if [ "$FAILED" -ne 0 ]; then
    exit 1
  fi
  if [ "$PASSED" -eq 0 ] && [ "$SKIPPED" -gt 0 ]; then
    echo -e "${RED}error: no tests were collected in any serving mode${NC}" >&2
    exit 1
  fi
else
  PASSED=0
  SKIPPED=0
  FAILED=0
  declare -a FAILED_NAMES=()

  while IFS='|' read -r group_name mode files; do
    echo -e "${CYAN}━━━ $group_name ($mode) ━━━${NC}"
    start_time=$(date +%s)

    log_file="$CORPUS_DIR/e2e-$group_name-$mode${LOG_SUFFIX}.log"
    console_dir="$CORPUS_DIR/console-$group_name-$mode${LOG_SUFFIX}"
    task_tmp_dir="$CORPUS_DIR/tmp-$group_name-$mode${LOG_SUFFIX}"
    mkdir -p "$console_dir" "$task_tmp_dir"

    env_console_file_level="${CONSOLE_FILE_LEVEL:-debug}"
    env_console_stdout_level="${CONSOLE_LEVEL:-warning}"

    port=""

    if [[ "$mode" == "prod" ]]; then
      port=$(_find_free_port)
    fi

    env_args=()
    if [ -n "$port" ]; then
      if [[ "$group_name" == docs-* ]]; then
        env_args+=("DOCS_E2E_PORT=$port")
      elif [[ "$group_name" == runtime-local ]]; then
        env_args+=("RUNTIME_LOCAL_PORT=$port")
      else
        env_args+=("E2E_PORT=$port")
      fi
    fi

    if [[ "$group_name" == docs-* ]]; then
      env_args+=("DOCS_E2E_TMP_DIR=$task_tmp_dir")
      env_args+=("DOCS_E2E_SERVER_LOG=$task_tmp_dir/server.log")
    elif [[ "$group_name" == runtime-local ]]; then
      env_args+=("RUNTIME_LOCAL_TMP_DIR=$task_tmp_dir")
    elif [[ "$group_name" == standalone ]]; then
      env_args+=("STANDALONE_TMP_DIR=$task_tmp_dir")
    else
      env_args+=("E2E_TMP_DIR=$task_tmp_dir")
      env_args+=("E2E_SERVER_LOG=$task_tmp_dir/server.log")
    fi

    env_cmd=(env)
    env_cmd+=("WEBCOMPY_RUN_E2E=1")
    if [ "$INCLUDE_CDN" -eq 1 ] || { [ "$EXPLICIT_GROUPS" -eq 1 ] && { [[ "$group_name" == "runtime-local" ]] || [[ "$group_name" == "standalone" ]]; }; }; then
      env_cmd+=("WEBCOMPY_RUN_E2E_CDN=1")
    fi
    for e in "${env_args[@]}"; do
      env_cmd+=("$e")
    done

    rc=0
    "${env_cmd[@]}" CONSOLE_LOG_DIR="$console_dir" \
       CONSOLE_FILE_LEVEL="$env_console_file_level" \
       CONSOLE_STDOUT_LEVEL="$env_console_stdout_level" \
       uv run python -m pytest $files ${PYTEST_EXTRA_ARGS[@]+"${PYTEST_EXTRA_ARGS[@]}"} --tb=short --serving-mode="$mode" > "$log_file" 2>&1 || rc=$?
    if [ "$rc" -eq 0 ]; then
      elapsed=$(($(date +%s) - start_time))
      echo -e "${GREEN}OK${NC}  $group_name ($mode)  ${elapsed}s${port:+  port=$port}"
      _print_console_logs "$console_dir" "$env_console_stdout_level"
      ((PASSED++)) || true
    elif [ "$group_name" = "file" ] && [ -z "$SERVING_MODE_FILTER" ] && [ "$rc" -eq 5 ]; then
      elapsed=$(($(date +%s) - start_time))
      echo -e "${YELLOW}SKIP${NC}  $group_name ($mode)  ${elapsed}s  (all tests deselected by collection filter)"
      ((SKIPPED++)) || true
    else
      elapsed=$(($(date +%s) - start_time))
      echo -e "${RED}FAIL${NC}  $group_name ($mode)  ${elapsed}s${port:+  port=$port}"
      _print_failure_summary "$log_file"
      _print_console_logs "$console_dir" "$env_console_stdout_level"
      echo "       Full test log: $log_file"
      echo "       Console logs: $console_dir/"
      ((FAILED++)) || true
      FAILED_NAMES+=("$group_name ($mode)")
    fi
  done <<< "$RUN_TASKS"

  echo ""
  echo "──────────────────────────────────────────────"
  echo -e "Total: ${GREEN}$PASSED passed${NC}, ${YELLOW}$SKIPPED skipped${NC}, ${RED}$FAILED failed${NC}"
  if [ ${#FAILED_NAMES[@]} -gt 0 ]; then
    echo "Failures:"
    for name in "${FAILED_NAMES[@]}"; do
      echo "  - $name"
    done
  fi
  echo "Logs saved to: $CORPUS_DIR"
  echo "──────────────────────────────────────────────"

  if [ "$FAILED" -ne 0 ]; then
    exit 1
  fi
  if [ "$PASSED" -eq 0 ] && [ "$SKIPPED" -gt 0 ]; then
    echo -e "${RED}error: no tests were collected in any serving mode${NC}" >&2
    exit 1
  fi
fi