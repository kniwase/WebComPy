"""Python-driven loading screen controller for the MicroPython main-thread runtime."""

import asyncio
import math
import time

from webcompy._mpy_renderer._gate import JsGate, is_js_nullish

STAGE_CEILINGS = (
    ("runtime_prepare", 35),
    ("runtime_download", 60),
    ("packages", 85),
    ("runtime_ready", 93),
    ("app_start", 97),
)
"""Ordered sequence of ``(stage_key, progress_ceiling)`` tuples."""

FIXED_CEILING = 97
"""Maximum trickled percentage shown prior to application completion."""

DEFAULT_MESSAGES = {
    "runtime_prepare": "Preparing Python runtime…",
    "runtime_download": "Downloading Python runtime…",
    "packages": "Installing packages…",
    "runtime_ready": "Runtime ready…",
    "app_start": "Starting app…",
}
"""Default English loading status messages keyed by stage."""


def _parse_float(raw: str, default: float) -> float:
    try:
        return float(raw)
    except ValueError:
        return default


def _parse_int(raw: str, default: int) -> int:
    try:
        return int(raw)
    except ValueError:
        return default


_PY_PROGRESS_EVENTS = (
    ("Loading Pyodide", "runtime_prepare"),
    ("Loading interpreter", "runtime_download"),
    ("Loaded interpreter", "packages"),
    ("Loaded Pyodide", "runtime_ready"),
)


def _find_stage_index(stage_key: str) -> int:
    for idx, pair in enumerate(STAGE_CEILINGS):
        if pair[0] == stage_key:
            return idx
    return -1


class LoadingController:
    """MicroPython controller driving ``#webcompy-loading`` stages and wake-up.

    Mirrors the staged progress, smooth CSS ``--wc-progress`` trickle,
    ``prefers-reduced-motion`` suppression, ``timeout_seconds`` stall watchdog,
    mount ``aria-busy``/``inert`` lifecycle, and fade/wake teardown without
    an inline JavaScript controller.

    Args:
        doc: Browser ``document`` object.
        gate: Active :class:`JsGate` boundary instance.
        config: Optional loading configuration dictionary supporting ``stages``,
            ``messages``, ``timeout_seconds``, ``fade_out_ms``, ``selector``,
            and ``interaction``.
        clock_fn: Optional monotonic clock callable returning seconds (used for tests).

    Raises:
        ValueError: If ``config["messages"]`` contains an unknown stage key.

    """

    def __init__(
        self,
        doc: object,
        gate: JsGate,
        config: object = None,
        clock_fn: object = None,
    ) -> None:
        self._doc = doc
        self._gate = gate
        self._js = gate.js_mod
        self._win = gate.window
        self._clock_fn = clock_fn

        cfg = config if isinstance(config, dict) else {}
        self._stages_enabled = bool(cfg.get("stages", True))
        raw_timeout = cfg.get("timeout_seconds", 30)
        self._timeout_seconds = float(raw_timeout) if raw_timeout is not None else 30.0
        self._selector = str(cfg.get("selector", "#webcompy-app") or "#webcompy-app")
        self._interaction = str(cfg.get("interaction", "block") or "block")
        raw_fade = cfg.get("fade_out_ms", 250)
        self._fade_out_ms = int(raw_fade) if raw_fade is not None else 250

        messages = {}
        for k, v in DEFAULT_MESSAGES.items():
            messages[k] = v
        custom_msgs = cfg.get("messages")
        if isinstance(custom_msgs, dict):
            valid_keys = tuple(pair[0] for pair in STAGE_CEILINGS)
            for k, v in custom_msgs.items():
                key_str = str(k)
                if key_str not in valid_keys:
                    raise ValueError(f"Unknown loading stage key in messages: {key_str!r}")
                messages[key_str] = str(v)
        self._messages = messages

        self._root = None
        self._status_el = None
        self._substatus_el = None
        self._bar_el = None
        self._timeout_el = None
        self._reload_el = None
        self._reduced_motion = False

        self._ceiling = STAGE_CEILINGS[0][1] if self._stages_enabled else FIXED_CEILING
        self._progress = 0.0
        self._show_sub = False
        self._completed = False
        self._error_shown = False
        self._started = False
        self._start_time = self._now_seconds()
        self._last_activity_at = self._start_time
        self._activity_seq = 0
        self._trickle_task = None
        self._watchdog_task = None
        self._win_listeners = []
        self._reload_proxy = None

    def _now_seconds(self) -> float:
        if callable(self._clock_fn):
            return float(self._clock_fn())  # type: ignore[arg-type]
        perf = getattr(self._win, "performance", None)
        if not is_js_nullish(perf, self._js) and hasattr(perf, "now"):
            raw = self._gate.safe_call(perf, "now", ())
            if not is_js_nullish(raw, self._js):
                return float(raw) / 1000.0  # type: ignore[arg-type]
        return time.time()

    def _read_attr(self, el: object, name: str) -> object:
        val = self._gate.safe_call(el, "getAttribute", (name,))
        if is_js_nullish(val, self._js):
            return None
        return str(val)

    def _has_attr(self, el: object, name: str) -> bool:
        raw = self._gate.safe_call(el, "hasAttribute", (name,))
        return not is_js_nullish(raw, self._js) and bool(raw)

    def _query_root(self, selector: str) -> object:
        if self._root is None:
            return None
        found = self._gate.safe_call(self._root, "querySelector", (selector,))
        return None if is_js_nullish(found, self._js) else found

    def _detect_reduced_motion(self) -> bool:
        mm = getattr(self._win, "matchMedia", None)
        if not callable(mm):
            return False
        try:
            mq = self._gate.safe_call(self._win, "matchMedia", ("(prefers-reduced-motion: reduce)",))
        except Exception:
            return False
        if is_js_nullish(mq, self._js):
            return False
        matches = self._gate.safe_get(mq, "matches")
        return not is_js_nullish(matches, self._js) and bool(matches)

    def start(self) -> None:
        """Attach to ``#webcompy-loading``, initialize UI state, and start background loops."""
        if self._started or self._completed:
            return
        self._started = True
        root = self._gate.safe_call(self._doc, "getElementById", ("webcompy-loading",))
        if is_js_nullish(root, self._js):
            return
        self._root = root

        fade_attr = self._read_attr(root, "data-wc-fade")
        if fade_attr is not None:
            fade_str = str(fade_attr).strip()
            if fade_str:
                self._fade_out_ms = _parse_int(fade_str, 250)
                style_obj = self._gate.safe_get(root, "style")
                if not is_js_nullish(style_obj, self._js):
                    self._gate.safe_call(style_obj, "setProperty", ("--wc-fade", f"{fade_str}ms"))

        timeout_attr = self._read_attr(root, "data-wc-timeout-seconds")
        if timeout_attr is not None:
            timeout_str = str(timeout_attr).strip()
            if timeout_str:
                self._timeout_seconds = _parse_float(timeout_str, self._timeout_seconds)

        self._status_el = self._query_root("[data-wc-status]")
        self._substatus_el = self._query_root("[data-wc-substatus]")
        self._bar_el = self._query_root("[data-wc-bar]")
        self._timeout_el = self._query_root("[data-wc-timeout]")
        self._reload_el = self._query_root("[data-wc-reload]")
        if self._timeout_el is not None:
            self._gate.safe_set(self._timeout_el, "hidden", True)

        self._reduced_motion = self._detect_reduced_motion()
        self._apply_mount_state()
        self._attach_listeners()

        self._start_time = self._now_seconds()
        self._last_activity_at = self._start_time
        if self._stages_enabled:
            self.set_stage("runtime_prepare")

        if self._timeout_seconds > 0:
            self._watchdog_task = asyncio.create_task(self._watchdog_loop())
        if not self._reduced_motion:
            self._trickle_task = asyncio.create_task(self._trickle_loop())

    def _apply_mount_state(self) -> None:
        if not self._selector:
            return
        mount = self._gate.safe_call(self._doc, "querySelector", (self._selector,))
        if is_js_nullish(mount, self._js):
            return
        self._gate.safe_call(mount, "setAttribute", ("aria-busy", "true"))
        if self._interaction == "inert":
            self._gate.safe_call(mount, "setAttribute", ("inert", ""))

    def _attach_listeners(self) -> None:
        def _on_progress(event: object) -> None:
            self.record_activity()
            if not self._stages_enabled:
                return
            detail = self._gate.safe_get(event, "detail")
            if is_js_nullish(detail, self._js) or not isinstance(detail, str):
                return
            for needle, stage_key in _PY_PROGRESS_EVENTS:
                if needle == detail:
                    self.set_stage(stage_key)
                    return
            if self._show_sub:
                self.set_substatus(detail)

        def _on_ready(_event: object) -> None:
            self.record_activity()
            if self._stages_enabled:
                self.set_stage("app_start")

        prog_proxy = self._gate.create_proxy(_on_progress)
        ready_proxy = self._gate.create_proxy(_on_ready)
        self._gate.safe_call(self._win, "addEventListener", ("py:progress", prog_proxy))
        self._gate.safe_call(self._win, "addEventListener", ("py:ready", ready_proxy))
        self._win_listeners.append(("py:progress", prog_proxy))
        self._win_listeners.append(("py:ready", ready_proxy))

        if self._reload_el is not None:

            def _on_reload(_event: object) -> None:
                loc = self._gate.safe_get(self._win, "location")
                if not is_js_nullish(loc, self._js):
                    self._gate.safe_call(loc, "reload", ())

            reload_proxy = self._gate.create_proxy(_on_reload)
            self._gate.safe_call(self._reload_el, "addEventListener", ("click", reload_proxy))
            self._reload_proxy = reload_proxy

    def record_activity(self) -> None:
        """Advance activity sequence counter and reset the stall watchdog window."""
        self._activity_seq += 1
        self._last_activity_at = self._now_seconds()

    def set_stage(self, stage_key: str, substatus: object = None) -> None:
        """Advance loading stage, update status text, and bump bar ceiling.

        Args:
            stage_key: One of the five stage keys in :data:`STAGE_CEILINGS`.
            substatus: Optional secondary status text line.

        """
        idx = _find_stage_index(stage_key)
        if idx < 0:
            return
        self.record_activity()
        if not self._stages_enabled:
            return
        if idx > 0:
            self._set_bar(float(STAGE_CEILINGS[idx - 1][1]))
        self._ceiling = STAGE_CEILINGS[idx][1]
        self._show_sub = stage_key == "packages"
        if self._status_el is not None:
            label = self._messages.get(stage_key, stage_key)
            self._gate.safe_set(self._status_el, "textContent", label)
        if substatus is not None:
            self.set_substatus(str(substatus))

    def set_substatus(self, text: str) -> None:
        """Update the secondary sub-status text element when present.

        Args:
            text: Sub-status string value.

        """
        self.record_activity()
        if not self._stages_enabled or self._substatus_el is None:
            return
        self._gate.safe_set(self._substatus_el, "textContent", text)

    def _set_bar(self, value: float, force: bool = False) -> None:
        if self._bar_el is None:
            return
        if not force and value <= self._progress:
            return
        self._progress = value
        style_obj = self._gate.safe_get(self._bar_el, "style")
        if not is_js_nullish(style_obj, self._js):
            self._gate.safe_call(style_obj, "setProperty", ("--wc-progress", str(value / 100.0)))

    async def _trickle_loop(self) -> None:
        while not self._completed and self._root is not None:
            if self._has_attr(self._root, "data-wc-complete"):
                return
            connected = self._gate.safe_get(self._root, "isConnected")
            if not is_js_nullish(connected, self._js) and not bool(connected):
                return
            elapsed = max(0.0, self._now_seconds() - self._start_time)
            ceiling = self._ceiling if self._stages_enabled else FIXED_CEILING
            target = float(ceiling) * (2.0 / math.pi) * math.atan(elapsed / 6.0)
            self._set_bar(target)
            await asyncio.sleep(0.05)

    async def _watchdog_loop(self) -> None:
        while not self._completed:
            seq = self._activity_seq
            remaining = self._timeout_seconds - (self._now_seconds() - self._last_activity_at)
            if remaining > 0.0:
                await asyncio.sleep(remaining)
            if self._completed:
                return
            if self._activity_seq != seq or (self._now_seconds() - self._last_activity_at) < self._timeout_seconds:
                continue
            if self._root is not None and self._has_attr(self._root, "data-wc-complete"):
                return
            if self._timeout_el is not None:
                self._gate.safe_set(self._timeout_el, "hidden", False)
            return

    def _cleanup_win_listeners(self) -> None:
        for ev_name, proxy in self._win_listeners:
            self._detach_listener(self._win, ev_name, proxy)
        self._win_listeners.clear()

    def _cleanup_listeners(self) -> None:
        self._cleanup_win_listeners()
        if self._reload_el is not None and self._reload_proxy is not None:
            self._detach_listener(self._reload_el, "click", self._reload_proxy)
            self._reload_proxy = None

    def _cancel_tasks(self) -> None:
        if self._trickle_task is not None and not self._trickle_task.done():
            self._trickle_task.cancel()
        if self._watchdog_task is not None and not self._watchdog_task.done():
            self._watchdog_task.cancel()
        self._trickle_task = None
        self._watchdog_task = None

    def show_error(self, message: object = None) -> None:
        """Display the timeout/reload error UI immediately while keeping the reload button active.

        Args:
            message: Optional error description to display in the substatus element.

        """
        if self._completed:
            return
        self._error_shown = True
        self._cancel_tasks()
        self._cleanup_win_listeners()
        if self._root is None:
            root = self._gate.safe_call(self._doc, "getElementById", ("webcompy-loading",))
            if not is_js_nullish(root, self._js):
                self._root = root
                self._substatus_el = self._query_root("[data-wc-substatus]")
                self._timeout_el = self._query_root("[data-wc-timeout]")
        if self._timeout_el is not None:
            self._gate.safe_set(self._timeout_el, "hidden", False)
        if isinstance(message, str):
            text = message.strip()
            if text and self._substatus_el is not None:
                self._gate.safe_call(self._substatus_el, "removeAttribute", ("aria-hidden",))
                self._gate.safe_set(self._substatus_el, "textContent", text)

    def _detach_listener(self, target: object, event_name: str, proxy: object) -> None:
        try:
            self._gate.safe_call(target, "removeEventListener", (event_name, proxy))
        except Exception:
            self._gate.destroy_proxy(proxy)
            return
        self._gate.destroy_proxy(proxy)

    def _swap_body_class(self, body_el: object, old_cls: str, new_cls: object) -> None:
        raw_cls = self._read_attr(body_el, "class")
        cls_text = "" if raw_cls is None else str(raw_cls)
        tokens = [tok for tok in cls_text.split() if tok]
        if old_cls not in tokens:
            return
        out = []
        for tok in tokens:
            if tok == old_cls:
                if new_cls is not None:
                    out.append(str(new_cls))
            else:
                out.append(tok)
        joined = " ".join(out)
        if joined:
            self._gate.safe_call(body_el, "setAttribute", ("class", joined))
        else:
            self._gate.safe_call(body_el, "removeAttribute", ("class",))

    async def complete(self) -> None:
        """Execute loading screen fade-out, mount attribute cleanup, and wake-up transition."""
        if self._completed:
            return
        self._completed = True
        self._error_shown = False
        self._cleanup_listeners()
        self._cancel_tasks()

        mount = self._gate.safe_call(self._doc, "querySelector", (self._selector,))
        if not is_js_nullish(mount, self._js):
            self._gate.safe_call(mount, "removeAttribute", ("aria-busy",))
            self._gate.safe_call(mount, "removeAttribute", ("inert",))

        if self._root is None:
            return

        self._set_bar(100.0, force=True)
        self._gate.safe_call(self._root, "setAttribute", ("data-wc-complete", ""))
        cur_cls = self._read_attr(self._root, "class")
        cls_base = "" if cur_cls is None else str(cur_cls).strip()
        new_cls = f"{cls_base} wc-fading".strip()
        self._gate.safe_call(self._root, "setAttribute", ("class", new_cls))

        body_el = self._gate.safe_call(self._doc, "querySelector", ("body",))
        if not is_js_nullish(body_el, self._js):
            self._swap_body_class(body_el, "wc-booting", "wc-waking")

        fade_ms = 0 if self._reduced_motion else max(0, self._fade_out_ms)
        if fade_ms > 0:
            await asyncio.sleep(float(fade_ms) / 1000.0)

        self._gate.safe_call(self._root, "remove", ())

        if not is_js_nullish(body_el, self._js):
            body_cls = self._read_attr(body_el, "class")
            tokens = [] if body_cls is None else str(body_cls).split()
            if "wc-waking" in tokens:
                wake_ms = 0 if self._reduced_motion else max(0, 300 - fade_ms)
                if wake_ms > 0:
                    await asyncio.sleep(float(wake_ms) / 1000.0)
                self._swap_body_class(body_el, "wc-waking", None)

    def dispose(self, force: bool = False) -> None:
        """Cancel background loading tasks and detach DOM listeners immediately.

        Args:
            force: When ``True``, detach the reload button listener even if error UI is shown.

        """
        self._completed = True
        if self._error_shown and not force:
            self._cleanup_win_listeners()
        else:
            self._cleanup_listeners()
        self._cancel_tasks()
