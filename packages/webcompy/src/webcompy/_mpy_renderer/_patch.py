"""Phase 2 UI IR / JSONL v1 DOM patch applier and synchronous event dispatcher."""

import json

from webcompy._mpy_renderer._gate import JsError, JsGate, is_js_nullish
from webcompy._mpy_renderer._security import SecurityPolicyError, validate_patch_op

EVENT_FLAG_PREVENT_DEFAULT = 1
"""Listener bitflag triggering synchronous ``event.preventDefault()``."""

EVENT_FLAG_STOP_PROPAGATION = 2
"""Listener bitflag triggering synchronous ``event.stopPropagation()``."""

EVENT_FLAG_CAPTURE = 4
"""Listener bitflag registering capture-phase event handling."""

EVENT_FLAG_AT_TARGET_ONLY = 8
"""Listener bitflag discarding bubbled events where target differs from currentTarget."""

_FILE_EVENT_TYPES = ("change", "drop")
_HAS_FILES_EVENT_TYPES = ("dragenter", "dragover", "drop")
_SCROLL_EVENT_TYPES = ("click", "submit")
_KEYBOARD_EVENT_TYPES = ("keydown", "keyup", "keypress")
_EDITABLE_TAGS = ("INPUT", "TEXTAREA", "SELECT")
_FOCUSABLE_SELECTOR = (
    "a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),"
    "textarea:not([disabled]),audio[controls],video[controls],"
    "[contenteditable='true'],[tabindex]:not([tabindex='-1'])"
)
_NAMESPACE_URIS = {
    "svg": "http://www.w3.org/2000/svg",
    "math": "http://www.w3.org/1998/Math/MathML",
}

_STANDARD_EVENT_PROPS = (
    "type",
    "bubbles",
    "cancelable",
    "key",
    "code",
    "button",
    "clientX",
    "clientY",
    "altKey",
    "ctrlKey",
    "metaKey",
    "shiftKey",
    "timeStamp",
)


def _try_get(gate: JsGate, obj: object, prop: str, default: object) -> object:
    try:
        return gate.safe_get(obj, prop)
    except Exception:
        return default


def _try_call(gate: JsGate, obj: object, method: str, args: object = None) -> object:
    try:
        return gate.safe_call(obj, method, args)
    except Exception:
        return None


class PatchApplier:
    """Apply validated UI IR JSONL v1 mutation batches onto the live DOM.

    Routes all mutations through :func:`validate_patch_op` and :class:`JsGate`,
    maintains shadow parent/child tracking for subtree listener cleanup on ``rm``
    and ``clr``, isolates per-op failures into ``dom_err`` reports, and delivers
    both live DOM events and Phase 1 Event Replay interactions to the worker.

    Args:
        nodes: Mutable mapping from node ID strings to live DOM nodes, seeded
            with snapshot IDs and ``"__head__"``, ``"__body__"``, ``"__doc__"``,
            and ``"__win__"``.
        doc: Browser ``document`` object.
        win: Browser ``window`` object.
        gate: Active :class:`JsGate` boundary instance.
        send_msg: Callback accepting a control dictionary posted back to the App Worker.
        children_ids: Optional initial ``parent_id -> list[child_id]`` map from
            Phase 1 snapshot traversal.
        parent_of: Optional initial ``child_id -> parent_id`` map from Phase 1.
        inert_ids: Optional mapping of inert node identifiers guarded against
            mutations.
        scroll_getter: Optional callable returning ``[x, y]`` scroll offsets.
        post_with_files: Optional callback ``(msg, raw_files)`` forwarding
            structured-cloned ``File`` handles without JSON coercion.

    """

    def __init__(
        self,
        nodes: dict,
        doc: object,
        win: object,
        gate: JsGate,
        send_msg: object,
        children_ids: object = None,
        parent_of: object = None,
        inert_ids: object = None,
        scroll_getter: object = None,
        post_with_files: object = None,
    ) -> None:
        self._nodes = nodes
        self._doc = doc
        self._win = win
        self._gate = gate
        self._js = gate.js_mod
        self._send_msg = send_msg
        self._children_ids: dict = children_ids if children_ids is not None else {}  # type: ignore[assignment]
        self._parent_of: dict = parent_of if parent_of is not None else {}  # type: ignore[assignment]
        self._inert_ids: dict = inert_ids if inert_ids is not None else {}  # type: ignore[assignment]
        self._scroll_getter = scroll_getter
        self._post_with_files = post_with_files
        self._listeners_by_hid = {}
        self._hids_by_node = {}
        self._hids_by_node_event = {}
        self._errors = []
        self._disposed = False
        self._latest_scroll_seq = 0
        self._scroll_timers = []
        self._ce_bindings = {}
        self._ce_node_to_bid = {}
        self._ce_settled = {}
        self._ce_pending = {}
        self._ce_microtask_proxies = []
        self._ce_cb_proxy = None
        self._applying_attr_nid = None
        self._composing_nodes = {}
        self._input_seq = {}
        self._doc_comp_listeners = []

        if "__head__" not in self._children_ids:
            self._children_ids["__head__"] = []
        if "__body__" not in self._children_ids:
            self._children_ids["__body__"] = []
        if "__body__" not in self._nodes and not is_js_nullish(doc, self._js):
            body_el = _try_get(self._gate, doc, "body", None)
            if not is_js_nullish(body_el, self._js):
                self._nodes["__body__"] = body_el
        if not is_js_nullish(doc, self._js):
            self._attach_composition_listeners()

    def _attach_composition_listeners(self) -> None:
        def _on_comp_start(event: object) -> None:
            if self._disposed:
                return
            nid = self._resolve_node_id(_try_get(self._gate, event, "target", None))
            if nid is not None:
                self._composing_nodes[str(nid)] = True

        def _on_comp_end(event: object) -> None:
            if self._disposed:
                return
            nid = self._resolve_node_id(_try_get(self._gate, event, "target", None))
            if nid is not None:
                self._composing_nodes.pop(str(nid), None)

        def _on_blur(event: object) -> None:
            if self._disposed:
                return
            nid = self._resolve_node_id(_try_get(self._gate, event, "target", None))
            if nid is not None:
                self._composing_nodes.pop(str(nid), None)

        for ev_name, fn in (
            ("compositionstart", _on_comp_start),
            ("compositionend", _on_comp_end),
            ("blur", _on_blur),
        ):
            proxy = self._gate.create_proxy(fn)
            try:
                self._gate.safe_call(self._doc, "addEventListener", (ev_name, proxy, True))
                self._doc_comp_listeners.append((ev_name, proxy))
            except Exception:
                self._gate.destroy_proxy(proxy)

    @property
    def errors(self) -> list:
        """Recorded per-op error dictionaries emitted as ``dom_err``."""
        return self._errors

    def _emit_msg(self, payload: dict) -> None:
        if callable(self._send_msg):
            self._send_msg(payload)

    def _emit_dom_err(self, batch_id: int, op_index: int, op_name: str, name: str, message: str) -> None:
        report = {
            "type": "dom_err",
            "batch_id": batch_id,
            "op_index": op_index,
            "op": op_name,
            "name": name,
            "message": message,
        }
        self._errors.append(report)
        self._emit_msg(report)

    def _require_node(self, node_id: str) -> object:
        if node_id not in self._nodes:
            raise JsError("NotFoundError", f"Unknown node identifier: {node_id}")
        return self._nodes[node_id]

    def _detach_child_from_parent(self, node_id: str) -> None:
        old_parent = self._parent_of.pop(node_id, None)
        if old_parent is None:
            return
        siblings = self._children_ids.get(old_parent)
        if isinstance(siblings, list) and node_id in siblings:
            siblings.remove(node_id)

    def _collect_subtree_ids(self, root_id: str, include_root: bool) -> list:
        out = []
        stack = [root_id]
        visited = {}
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited[cur] = True
            if include_root or cur != root_id:
                out.append(cur)
            children = self._children_ids.get(cur)
            if isinstance(children, list):
                for child_id in children:
                    stack.append(child_id)
        return out

    def _remove_listener_by_hid(self, hid: str) -> None:
        entry = self._listeners_by_hid.pop(hid, None)
        if entry is None:
            return
        target_id, event_type, capture, proxy = entry
        node_hids = self._hids_by_node.get(target_id)
        if isinstance(node_hids, list) and hid in node_hids:
            node_hids.remove(hid)
            if not node_hids:
                self._hids_by_node.pop(target_id, None)
        ev_key = (target_id, event_type)
        ev_hids = self._hids_by_node_event.get(ev_key)
        if isinstance(ev_hids, list) and hid in ev_hids:
            ev_hids.remove(hid)
            if not ev_hids:
                self._hids_by_node_event.pop(ev_key, None)

        target = self._nodes.get(target_id)
        if target is not None:
            _try_call(self._gate, target, "removeEventListener", (event_type, proxy, capture))
        self._gate.destroy_proxy(proxy)

    def _detach_node_listeners(self, node_id: str) -> None:
        hids = self._hids_by_node.get(node_id)
        if not isinstance(hids, list):
            return
        for hid in list(hids):
            self._remove_listener_by_hid(hid)

    def _detach_ce_binding_for_node(self, node_id: str) -> None:
        bid = self._ce_node_to_bid.pop(node_id, None)
        if bid is None:
            return
        self._ce_bindings.pop(bid, None)
        self._ce_settled.pop(bid, None)
        self._ce_pending.pop(bid, None)
        node = self._nodes.get(node_id)
        if node is not None:
            try:
                self._gate.safe_set(node, "__wcp_bid__", None)
                self._gate.safe_set(node, "__wcp_cb__", None)
            except Exception:
                return

    def _cleanup_subtree(self, root_id: str, include_root: bool) -> None:
        ids = self._collect_subtree_ids(root_id, include_root)
        discard_children = getattr(self._children_ids, "discard", None)
        discard_parent = getattr(self._parent_of, "discard", None)
        discard_nodes = getattr(self._nodes, "discard", None)
        for nid in ids:
            self._detach_node_listeners(nid)
            self._detach_ce_binding_for_node(nid)
            self._composing_nodes.pop(nid, None)
            self._input_seq.pop(nid, None)
            if callable(discard_children):
                discard_children(nid)
            else:
                self._children_ids.pop(nid, None)
            if callable(discard_parent):
                discard_parent(nid)
            else:
                self._parent_of.pop(nid, None)
            if nid not in ("__head__", "__body__", "__doc__", "__win__"):
                if callable(discard_nodes):
                    discard_nodes(nid)
                else:
                    self._nodes.pop(nid, None)
        if not include_root:
            self._children_ids[root_id] = []

    def _require_not_inert(self, node_id: str) -> None:
        if node_id in self._inert_ids:
            raise SecurityPolicyError(f"Blocked mutation on inert node: {node_id}")

    def _check_subtree_no_inert(self, root_id: str) -> None:
        stack = list(self._children_ids.get(root_id, ()))
        visited = {}
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited[cur] = True
            if cur in self._inert_ids:
                raise SecurityPolicyError(f"Blocked mutation affecting inert child: {cur}")
            for child_id in self._children_ids.get(cur, ()):
                if child_id not in visited:
                    stack.append(child_id)

    def _read_has_files(self, event: object) -> bool:
        dt = _try_get(self._gate, event, "dataTransfer", None)
        if is_js_nullish(dt, self._js):
            return False
        files_obj = _try_get(self._gate, dt, "files", None)
        if not is_js_nullish(files_obj, self._js):
            if isinstance(files_obj, (list, tuple)):
                if len(files_obj) > 0:
                    return True
            elif self._gate.js_length(files_obj) > 0:
                return True
        types_obj = _try_get(self._gate, dt, "types", None)
        if not is_js_nullish(types_obj, self._js):
            if isinstance(types_obj, (list, tuple)):
                return "Files" in types_obj
            t_len = self._gate.js_length(types_obj)
            for idx in range(t_len):
                val = _try_get(self._gate, types_obj, str(idx), None)
                if val == "Files":
                    return True
            contains_fn = _try_get(self._gate, types_obj, "contains", None)
            if callable(contains_fn):
                res = _try_call(self._gate, types_obj, "contains", ("Files",))
                if bool(res):
                    return True
        return False

    def _extract_raw_files(self, event_type: str, event: object, fallback_target: object) -> object:
        if event_type == "change":
            ev_target = _try_get(self._gate, event, "target", None)
            src = ev_target if not is_js_nullish(ev_target, self._js) else fallback_target
            raw_files = _try_get(self._gate, src, "files", None)
        elif event_type == "drop":
            dt = _try_get(self._gate, event, "dataTransfer", None)
            if is_js_nullish(dt, self._js):
                return None
            raw_files = _try_get(self._gate, dt, "files", None)
        else:
            return None
        if is_js_nullish(raw_files, self._js):
            return None
        if isinstance(raw_files, (list, tuple)):
            return raw_files if len(raw_files) > 0 else None
        return raw_files if self._gate.js_length(raw_files) > 0 else None

    def _is_empty_change_files(self, event_type: str, event: object, fallback_target: object) -> bool:
        if event_type != "change":
            return False
        ev_target = _try_get(self._gate, event, "target", None)
        src = ev_target if not is_js_nullish(ev_target, self._js) else fallback_target
        raw_files = _try_get(self._gate, src, "files", None)
        if is_js_nullish(raw_files, self._js):
            return False
        if isinstance(raw_files, (list, tuple)):
            return len(raw_files) == 0
        return self._gate.js_length(raw_files) == 0

    def _schedule_scroll_to(self, x: int, y: int, attempts_left: int, nav_seq: int, delay_ms: int = 0) -> None:
        if self._disposed or nav_seq != self._latest_scroll_seq:
            return
        if y <= 0 and delay_ms == 0:
            self._gate.safe_call(self._win, "scrollTo", (x, 0))

        def _try_scroll(_arg: object = None) -> None:
            if self._disposed or nav_seq != self._latest_scroll_seq:
                return
            if y <= 0:
                cur_y_raw = _try_get(self._gate, self._win, "scrollY", 0)
                cur_y = 0 if is_js_nullish(cur_y_raw, self._js) else int(cur_y_raw)  # type: ignore[arg-type]
                if cur_y != 0:
                    self._gate.safe_call(self._win, "scrollTo", (x, 0))
                return
            doc_el = _try_get(self._gate, self._doc, "documentElement", None)
            body_el = _try_get(self._gate, self._doc, "body", None)
            el_sh_raw = _try_get(self._gate, doc_el, "scrollHeight", 0) if not is_js_nullish(doc_el, self._js) else 0
            body_sh_raw = (
                _try_get(self._gate, body_el, "scrollHeight", 0) if not is_js_nullish(body_el, self._js) else 0
            )
            el_sh = 0 if is_js_nullish(el_sh_raw, self._js) else int(el_sh_raw)  # type: ignore[arg-type]
            body_sh = 0 if is_js_nullish(body_sh_raw, self._js) else int(body_sh_raw)  # type: ignore[arg-type]
            doc_height = el_sh if el_sh >= body_sh else body_sh
            if doc_height < 0:
                doc_height = 0
            vh_raw = _try_get(self._gate, self._win, "innerHeight", 0)
            vh = 0 if is_js_nullish(vh_raw, self._js) else int(vh_raw)  # type: ignore[arg-type]
            max_y = doc_height - vh
            if max_y < 0:
                max_y = 0
            if y > max_y and attempts_left > 0:
                set_to = _try_get(self._gate, self._win, "setTimeout", None)
                if not is_js_nullish(set_to, self._js):
                    self._schedule_scroll_to(x, y, attempts_left - 1, nav_seq, 16)
                    return
            clamped_y = 0 if y < 0 else (y if y <= max_y else max_y)
            self._gate.safe_call(self._win, "scrollTo", (x, clamped_y))

        set_to = _try_get(self._gate, self._win, "setTimeout", None)
        if not is_js_nullish(set_to, self._js):
            holder: list = [None, None]

            def _cb(_arg: object = None) -> None:
                entry = holder[0]
                if entry is not None and entry in self._scroll_timers:
                    self._scroll_timers.remove(entry)
                if holder[1] is not None:
                    self._gate.destroy_proxy(holder[1])
                    holder[1] = None
                _try_scroll()

            proxy = self._gate.create_proxy(_cb)
            holder[1] = proxy
            timer_id = self._gate.safe_call(self._win, "setTimeout", (proxy, delay_ms))
            entry = (timer_id, proxy)
            holder[0] = entry
            self._scroll_timers.append(entry)
            return
        _try_scroll()

    def _ensure_ce_cb_proxy(self) -> object:
        if self._ce_cb_proxy is not None:
            return self._ce_cb_proxy

        def _on_ce_cb(
            raw_bid: object,
            kind_code: object,
            attr_name: object = None,
            attr_val: object = None,
        ) -> None:
            if self._disposed:
                return
            bid = int(raw_bid)  # type: ignore[arg-type]
            nid = self._ce_bindings.get(bid)
            if nid is None:
                return
            code = int(kind_code)  # type: ignore[arg-type]
            if code == 3:
                if self._applying_attr_nid == nid:
                    return
                name_str = "" if is_js_nullish(attr_name, self._js) else str(attr_name)
                val_out = None if is_js_nullish(attr_val, self._js) else str(attr_val)
                self._emit_msg({"type": "ce_ev", "bid": bid, "kind": "attr", "name": name_str, "value": val_out})
                return
            if code == 1 or code == 2:
                self._schedule_ce_conn_flush(bid)

        self._ce_cb_proxy = self._gate.create_proxy(_on_ce_cb)
        return self._ce_cb_proxy

    def _schedule_ce_conn_flush(self, bid: int) -> None:
        if self._ce_pending.get(bid):
            return
        self._ce_pending[bid] = True

        def _flush_conn(_arg: object = None) -> None:
            self._ce_pending.pop(bid, None)
            if self._disposed:
                return
            nid = self._ce_bindings.get(bid)
            if nid is None:
                return
            node = self._nodes.get(nid)
            if node is None:
                return
            raw_conn = _try_get(self._gate, node, "isConnected", False)
            cur_conn = False if is_js_nullish(raw_conn, self._js) else bool(raw_conn)
            prev_conn = bool(self._ce_settled.get(bid, False))
            if cur_conn != prev_conn:
                self._ce_settled[bid] = cur_conn
                self._emit_msg(
                    {
                        "type": "ce_ev",
                        "bid": bid,
                        "kind": "mount" if cur_conn else "unmount",
                    }
                )

        qm = _try_get(self._gate, self._win, "queueMicrotask", None)
        if not is_js_nullish(qm, self._js):
            proxy_holder: list = [None]

            def _wrapped(_arg: object = None) -> None:
                p = proxy_holder[0]
                if p is not None and p in self._ce_microtask_proxies:
                    self._ce_microtask_proxies.remove(p)
                if p is not None:
                    self._gate.destroy_proxy(p)
                    proxy_holder[0] = None
                _flush_conn()

            proxy = self._gate.create_proxy(_wrapped)
            proxy_holder[0] = proxy
            self._ce_microtask_proxies.append(proxy)
            self._gate.safe_call(self._win, "queueMicrotask", (proxy,))
            return
        _flush_conn()

    def _resolve_node_id(self, node: object) -> object:
        if is_js_nullish(node, self._js):
            return None
        wcp_id = _try_get(self._gate, node, "__wcp_id", None)
        if not is_js_nullish(wcp_id, self._js) and str(wcp_id):
            return str(wcp_id)
        attr_id = _try_call(self._gate, node, "getAttribute", ("data-wc-id",))
        if not is_js_nullish(attr_id, self._js) and str(attr_id):
            return str(attr_id)
        return None

    def _is_editable_node(self, node: object) -> bool:
        if is_js_nullish(node, self._js):
            return False
        tag_raw = _try_get(self._gate, node, "tagName", None)
        if is_js_nullish(tag_raw, self._js):
            tag_raw = _try_get(self._gate, node, "nodeName", None)
        if not is_js_nullish(tag_raw, self._js) and str(tag_raw).upper() in _EDITABLE_TAGS:
            return True
        editable_raw = _try_get(self._gate, node, "isContentEditable", False)
        return not is_js_nullish(editable_raw, self._js) and bool(editable_raw)

    def _is_at_trap_boundary(self, container: object, shift: bool) -> bool:
        if is_js_nullish(container, self._js):
            return False
        raw_nodes = _try_call(self._gate, container, "querySelectorAll", (_FOCUSABLE_SELECTOR,))
        if is_js_nullish(raw_nodes, self._js):
            return False
        if isinstance(raw_nodes, (list, tuple)):
            focusable = list(raw_nodes)
        else:
            count = self._gate.js_length(raw_nodes)
            focusable = [self._gate.safe_get(raw_nodes, idx) for idx in range(count)]
        if not focusable:
            return False
        active_el = _try_get(self._gate, self._doc, "activeElement", None)
        if is_js_nullish(active_el, self._js):
            return True
        if self._gate.same_js(active_el, container):
            return True
        if shift:
            return self._gate.same_js(active_el, focusable[0])
        return self._gate.same_js(active_el, focusable[-1])

    def _should_prevent_key(self, event: object, target: object, rules: list) -> bool:
        raw_key = _try_get(self._gate, event, "key", None)
        if is_js_nullish(raw_key, self._js):
            return False
        key_str = str(raw_key)
        key_lower = key_str.lower()
        ctrl_raw = _try_get(self._gate, event, "ctrlKey", False)
        meta_raw = _try_get(self._gate, event, "metaKey", False)
        shift_raw = _try_get(self._gate, event, "shiftKey", False)
        ctrl_or_meta = (not is_js_nullish(ctrl_raw, self._js) and bool(ctrl_raw)) or (
            not is_js_nullish(meta_raw, self._js) and bool(meta_raw)
        )
        shift = not is_js_nullish(shift_raw, self._js) and bool(shift_raw)
        for rule in rules:
            r_key = str(rule.get("key", ""))
            if not r_key:
                continue
            if rule.get("ctrl_or_meta"):
                if not ctrl_or_meta or key_lower != r_key.lower():
                    continue
            elif key_str != r_key:
                continue
            if rule.get("ignore_editable"):
                ev_target = _try_get(self._gate, event, "target", None)
                active_el = _try_get(self._gate, self._doc, "activeElement", None)
                if self._is_editable_node(ev_target) or self._is_editable_node(active_el):
                    continue
            if rule.get("trap_container") and not self._is_at_trap_boundary(target, shift):
                continue
            return True
        return False

    def _resolve_event_target_id(self, event: object, fallback_target_id: str) -> object:
        ev_target = _try_get(self._gate, event, "target", None)
        resolved = self._resolve_node_id(ev_target)
        if resolved is not None:
            return resolved
        return None if fallback_target_id in ("__doc__", "__win__") else fallback_target_id

    def _capture_event_payload(
        self,
        event: object,
        fallback_target: object,
        capture_props: list,
    ) -> dict:
        payload = {}
        for prop in _STANDARD_EVENT_PROPS:
            val = _try_get(self._gate, event, prop, None)
            safe_val = self._gate.to_json_safe(val)
            if safe_val is not None:
                payload[prop] = safe_val
        ev_target = _try_get(self._gate, event, "target", None)
        prop_source = ev_target if not is_js_nullish(ev_target, self._js) else fallback_target
        if not is_js_nullish(prop_source, self._js):
            for prop in capture_props:
                prop_name = str(prop)
                val = _try_get(self._gate, prop_source, prop_name, None)
                safe_val = self._gate.to_json_safe(val)
                if safe_val is not None:
                    payload[prop_name] = safe_val
        return payload

    def _apply_one(self, op: list, kind: str) -> None:
        if kind == "cr":
            nid = str(op[1])
            raw_tag = str(op[2]).strip()
            ns_key = None if len(op) < 4 or op[3] is None else str(op[3])
            if ns_key is not None and ns_key in _NAMESPACE_URIS:
                el = self._gate.safe_call(self._doc, "createElementNS", (_NAMESPACE_URIS[ns_key], raw_tag))
            else:
                el = self._gate.safe_call(self._doc, "createElement", (raw_tag.lower(),))
            self._gate.safe_set(el, "__wcp_id", nid)
            self._nodes[nid] = el
            self._children_ids[nid] = []
            return

        if kind == "ct":
            nid = str(op[1])
            text = "" if op[2] is None else str(op[2])
            tn = self._gate.safe_call(self._doc, "createTextNode", (text,))
            self._gate.safe_set(tn, "__wcp_id", nid)
            self._nodes[nid] = tn
            return

        if kind == "cc":
            nid = str(op[1])
            data = "" if op[2] is None else str(op[2])
            cn = self._gate.safe_call(self._doc, "createComment", (data,))
            self._gate.safe_set(cn, "__wcp_id", nid)
            self._nodes[nid] = cn
            return

        if kind == "sp":
            nid = str(op[1])
            self._require_not_inert(nid)
            new_nid = str(op[2])
            utf16_offset = int(op[3])
            node = self._require_node(nid)
            new_tn = self._gate.safe_call(node, "splitText", (utf16_offset,))
            self._gate.safe_set(new_tn, "__wcp_id", new_nid)
            self._nodes[new_nid] = new_tn
            parent_id = self._parent_of.get(nid)
            if isinstance(parent_id, str):
                self._parent_of[new_nid] = parent_id
                siblings = self._children_ids.get(parent_id)
                if isinstance(siblings, list):
                    if nid in siblings:
                        pos = siblings.index(nid)
                        siblings.insert(pos + 1, new_nid)
                    else:
                        siblings.append(new_nid)
            return

        if kind == "ins":
            parent_id = str(op[1])
            nid = str(op[2])
            self._require_not_inert(parent_id)
            self._require_not_inert(nid)
            before_raw = op[3] if len(op) >= 4 else None
            before_id = None if before_raw is None else str(before_raw)
            parent = self._require_node(parent_id)
            child = self._require_node(nid)
            if before_id is None:
                self._gate.safe_call(parent, "appendChild", (child,))
            else:
                ref = self._require_node(before_id)
                self._gate.safe_call(parent, "insertBefore", (child, ref))
            self._detach_child_from_parent(nid)
            self._parent_of[nid] = parent_id
            if parent_id not in self._children_ids:
                self._children_ids[parent_id] = []
            dest_list = self._children_ids[parent_id]
            if before_id is not None and before_id in dest_list:
                dest_list.insert(dest_list.index(before_id), nid)
            else:
                dest_list.append(nid)
            return

        if kind == "rm":
            nid = str(op[1])
            self._require_not_inert(nid)
            self._check_subtree_no_inert(nid)
            node = self._require_node(nid)
            self._detach_child_from_parent(nid)
            self._cleanup_subtree(nid, True)
            self._gate.safe_call(node, "remove", ())
            return

        if kind == "clr":
            nid = str(op[1])
            self._require_not_inert(nid)
            self._check_subtree_no_inert(nid)
            node = self._require_node(nid)
            self._cleanup_subtree(nid, False)
            self._gate.safe_set(node, "textContent", "")
            return

        if kind == "at":
            nid = str(op[1])
            self._require_not_inert(nid)
            name = str(op[2])
            val = op[3]
            node = self._require_node(nid)
            prev_applying = self._applying_attr_nid
            self._applying_attr_nid = nid
            try:
                if val is None:
                    self._gate.safe_call(node, "removeAttribute", (name,))
                else:
                    self._gate.safe_call(node, "setAttribute", (name, str(val)))
            finally:
                self._applying_attr_nid = prev_applying
            return

        if kind == "pr":
            nid = str(op[1])
            self._require_not_inert(nid)
            prop = str(op[2])
            val = op[3]
            node = self._require_node(nid)
            if prop == "value":
                if nid in self._composing_nodes:
                    return
                if len(op) >= 5 and op[4] is not None:
                    op_seq = int(op[4])
                    latest_seq = self._input_seq.get(nid, 0)
                    if op_seq < latest_seq:
                        return
                active_el = _try_get(self._gate, self._doc, "activeElement", None)
                if not is_js_nullish(active_el, self._js) and self._gate.same_js(active_el, node):
                    val_str = "" if val is None else str(val)
                    cur_val = _try_get(self._gate, node, "value", None)
                    if not is_js_nullish(cur_val, self._js) and str(cur_val) == val_str:
                        return
            self._gate.safe_set(node, prop, val)
            return

        if kind == "tx":
            nid = str(op[1])
            self._require_not_inert(nid)
            text = "" if op[2] is None else str(op[2])
            node = self._require_node(nid)
            raw_nt = _try_get(self._gate, node, "nodeType", 1)
            nt = 1 if is_js_nullish(raw_nt, self._js) else int(raw_nt)  # type: ignore[arg-type]
            if nt == 3 or nt == 8:
                self._gate.safe_set(node, "data", text)
            else:
                self._check_subtree_no_inert(nid)
                self._cleanup_subtree(nid, False)
                self._gate.safe_set(node, "textContent", text)
            return

        if kind == "on":
            target_id = str(op[1])
            self._require_not_inert(target_id)
            event_type = str(op[2])
            flags = int(op[3])
            hid = str(op[4])
            raw_capture_props = op[5] if len(op) >= 6 and op[5] is not None else ()
            capture_props = list(raw_capture_props)
            raw_prevent_rules = op[6] if len(op) >= 7 and isinstance(op[6], list) else ()
            prevent_rules = list(raw_prevent_rules)
            target = self._require_node(target_id)
            capture = bool(flags & EVENT_FLAG_CAPTURE)
            prevent = bool(flags & EVENT_FLAG_PREVENT_DEFAULT)
            stop = bool(flags & EVENT_FLAG_STOP_PROPAGATION)
            at_target_only = bool(flags & EVENT_FLAG_AT_TARGET_ONLY)

            if hid in self._listeners_by_hid:
                self._remove_listener_by_hid(hid)

            def _on_dom_event(event: object) -> None:
                if self._disposed:
                    return
                if at_target_only:
                    ev_target = _try_get(self._gate, event, "target", None)
                    cur_target = _try_get(self._gate, event, "currentTarget", None)
                    expected = target if is_js_nullish(cur_target, self._js) else cur_target
                    if is_js_nullish(ev_target, self._js) or not self._gate.same_js(ev_target, expected):
                        return
                if prevent or (prevent_rules and self._should_prevent_key(event, target, prevent_rules)):
                    _try_call(self._gate, event, "preventDefault", ())
                if stop:
                    _try_call(self._gate, event, "stopPropagation", ())
                resolved_tid = self._resolve_event_target_id(event, target_id)
                payload = self._capture_event_payload(event, target, capture_props)
                if event_type == "input" and "value" in payload:
                    rec_nid = str(resolved_tid) if resolved_tid is not None else target_id
                    next_seq = self._input_seq.get(rec_nid, 0) + 1
                    self._input_seq[rec_nid] = next_seq
                    payload["input_seq"] = next_seq
                active_el = _try_get(self._gate, self._doc, "activeElement", None)
                active_id = self._resolve_node_id(active_el)
                if active_id is not None:
                    payload["active_element_id"] = active_id
                if event_type in _KEYBOARD_EVENT_TYPES:
                    ev_t = _try_get(self._gate, event, "target", None)
                    payload["target_editable"] = self._is_editable_node(ev_t)
                    payload["active_editable"] = self._is_editable_node(active_el)
                if event_type in _HAS_FILES_EVENT_TYPES:
                    payload["has_files"] = self._read_has_files(event)
                msg = {
                    "type": "ev",
                    "hid": hid,
                    "nid": target_id,
                    "ev": payload,
                }
                if resolved_tid is not None:
                    msg["target_id"] = resolved_tid
                if event_type in _SCROLL_EVENT_TYPES and callable(self._scroll_getter):
                    msg["scroll"] = self._scroll_getter()
                raw_files = self._extract_raw_files(event_type, event, target)
                if raw_files is not None:
                    if callable(self._post_with_files):
                        self._post_with_files(msg, raw_files)
                        return
                    if isinstance(raw_files, (list, tuple)):
                        payload["files"] = list(raw_files)
                    else:
                        f_len = self._gate.js_length(raw_files)
                        payload["files"] = [self._gate.safe_get(raw_files, idx) for idx in range(f_len)]
                elif self._is_empty_change_files(event_type, event, target):
                    payload["files"] = []
                self._emit_msg(msg)

            proxy = self._gate.create_proxy(_on_dom_event)
            self._gate.safe_call(target, "addEventListener", (event_type, proxy, capture))
            self._listeners_by_hid[hid] = (target_id, event_type, capture, proxy)
            if target_id not in self._hids_by_node:
                self._hids_by_node[target_id] = []
            self._hids_by_node[target_id].append(hid)
            ev_key = (target_id, event_type)
            if ev_key not in self._hids_by_node_event:
                self._hids_by_node_event[ev_key] = []
            self._hids_by_node_event[ev_key].append(hid)
            return

        if kind == "off":
            hid = str(op[3])
            self._remove_listener_by_hid(hid)
            return

        if kind == "call":
            nid = str(op[1])
            self._require_not_inert(nid)
            method = str(op[2])
            raw_args = op[3] if len(op) >= 4 and op[3] is not None else ()
            js_args = [self._gate.to_js_json(arg) if isinstance(arg, (dict, list)) else arg for arg in raw_args]
            node = self._require_node(nid)
            self._gate.safe_call(node, method, js_args)
            return

        if kind == "title":
            title_text = "" if op[1] is None else str(op[1])
            self._gate.safe_set(self._doc, "title", title_text)
            return

        if kind == "nav":
            mode = str(op[1])
            url = str(op[2])
            state = op[3] if len(op) >= 4 else None
            hist = self._gate.safe_get(self._win, "history")
            js_state = None if state is None else self._gate.to_js_json(state)
            hist_method = "pushState" if mode == "push" else "replaceState"
            self._gate.safe_call(hist, hist_method, (js_state, "", url))
            return

        if kind == "ck":
            cookie_val = "" if op[1] is None else str(op[1])
            self._gate.safe_set(self._doc, "cookie", cookie_val)
            return

        if kind == "st_set":
            area = str(op[1])
            key = str(op[2])
            val = "" if op[3] is None else str(op[3])
            storage_prop = "localStorage" if area == "local" else "sessionStorage"
            try:
                store = self._gate.safe_get(self._win, storage_prop)
                if not is_js_nullish(store, self._js):
                    self._gate.safe_call(store, "setItem", (key, val))
            except Exception:
                return
            return

        if kind == "st_rm":
            area = str(op[1])
            key = str(op[2])
            storage_prop = "localStorage" if area == "local" else "sessionStorage"
            try:
                store = self._gate.safe_get(self._win, storage_prop)
                if not is_js_nullish(store, self._js):
                    self._gate.safe_call(store, "removeItem", (key,))
            except Exception:
                return
            return

        if kind == "scroll_mode":
            try:
                hist = self._gate.safe_get(self._win, "history")
                if not is_js_nullish(hist, self._js):
                    self._gate.safe_set(hist, "scrollRestoration", str(op[1]))
            except Exception:
                return
            return

        if kind == "scroll_to":
            x = int(op[1])
            y = int(op[2])
            max_attempts = int(op[3])
            if max_attempts < 0:
                max_attempts = 0
            nav_seq = int(op[4])
            if nav_seq < self._latest_scroll_seq:
                return
            self._latest_scroll_seq = nav_seq
            self._schedule_scroll_to(x, y, max_attempts, nav_seq)
            return

        if kind == "ce_def":
            tag = str(op[1]).lower()
            raw_obs = op[2] if len(op) >= 3 and op[2] is not None else ()
            obs = [str(a) for a in raw_obs]
            self._gate.define_custom_element(tag, obs)
            return

        if kind == "ce_bind":
            nid = str(op[1])
            bid = int(op[2])
            self._require_not_inert(nid)
            node = self._require_node(nid)
            prev_bid = self._ce_node_to_bid.get(nid)
            if prev_bid is not None and prev_bid != bid:
                self._detach_ce_binding_for_node(nid)
            self._ce_bindings[bid] = nid
            self._ce_node_to_bid[nid] = bid
            raw_conn = _try_get(self._gate, node, "isConnected", False)
            self._ce_settled[bid] = False if is_js_nullish(raw_conn, self._js) else bool(raw_conn)
            self._gate.safe_set(node, "__wcp_bid__", bid)
            self._gate.safe_set(node, "__wcp_cb__", self._ensure_ce_cb_proxy())
            return

        if kind == "ce_unbind":
            nid = str(op[1])
            bid = int(op[2])
            if self._ce_node_to_bid.get(nid) == bid:
                self._detach_ce_binding_for_node(nid)
            else:
                self._ce_bindings.pop(bid, None)
                self._ce_settled.pop(bid, None)
                self._ce_pending.pop(bid, None)

    def apply_batch(self, batch_id: int, jsonl: str) -> int:
        """Decode and apply one JSONL patch batch with per-operation error isolation.

        Args:
            batch_id: Monotonically increasing batch identifier from the worker.
            jsonl: Newline-delimited JSON array operations.

        Returns:
            Number of instructions applied cleanly without error.

        """
        if self._disposed or not jsonl:
            return 0
        applied = 0
        op_index = 0
        for raw_line in jsonl.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            op_name = ""
            try:
                op = json.loads(line)
                if isinstance(op, list) and op:
                    op_name = str(op[0])
                kind = validate_patch_op(op)
                self._apply_one(op, kind)
                applied += 1
            except SecurityPolicyError as exc:
                self._emit_dom_err(batch_id, op_index, op_name, exc.name, exc.message)
            except JsError as exc:
                self._emit_dom_err(batch_id, op_index, op_name, exc.name, exc.message)
            except Exception as exc:
                self._emit_dom_err(batch_id, op_index, op_name, type(exc).__name__, str(exc))
            op_index += 1
        return applied

    def replay_events(self, queued_events: list) -> int:
        """Replay queued Phase 1 events onto hydrated Phase 2 listeners in order.

        Args:
            queued_events: Ordered ``[node_id, event_type, payload]`` records.

        Returns:
            Total number of ``ev`` messages forwarded to the App Worker.

        """
        if self._disposed or not queued_events:
            return 0
        dispatched = 0
        for record in queued_events:
            if not isinstance(record, (list, tuple)) or len(record) < 3:
                continue
            node_id = str(record[0])
            event_type = str(record[1])
            payload = record[2] if isinstance(record[2], dict) else {}
            hids = self._hids_by_node_event.get((node_id, event_type))
            if not isinstance(hids, list):
                continue
            for hid in list(hids):
                self._emit_msg(
                    {
                        "type": "ev",
                        "hid": hid,
                        "nid": node_id,
                        "target_id": node_id,
                        "ev": payload,
                    }
                )
                dispatched += 1
        return dispatched

    def dispose(self) -> None:
        """Detach all registered DOM event listeners, timers, and custom element hooks."""
        if self._disposed:
            return
        self._disposed = True
        for hid in list(self._listeners_by_hid):
            self._remove_listener_by_hid(hid)
        self._listeners_by_hid.clear()
        self._hids_by_node.clear()
        self._hids_by_node_event.clear()
        for timer_id, proxy in self._scroll_timers:
            try:
                self._gate.safe_call(self._win, "clearTimeout", (timer_id,))
            except Exception:
                timer_id = None
            if proxy is not None:
                self._gate.destroy_proxy(proxy)
        self._scroll_timers.clear()
        for nid in list(self._ce_node_to_bid):
            self._detach_ce_binding_for_node(nid)
        self._ce_bindings.clear()
        self._ce_node_to_bid.clear()
        self._ce_settled.clear()
        self._ce_pending.clear()
        for proxy in self._ce_microtask_proxies:
            self._gate.destroy_proxy(proxy)
        self._ce_microtask_proxies.clear()
        if self._ce_cb_proxy is not None:
            self._gate.destroy_proxy(self._ce_cb_proxy)
            self._ce_cb_proxy = None
        for ev_name, proxy in self._doc_comp_listeners:
            _try_call(self._gate, self._doc, "removeEventListener", (ev_name, proxy, True))
            self._gate.destroy_proxy(proxy)
        self._doc_comp_listeners.clear()
        self._composing_nodes.clear()
        self._input_seq.clear()
