"""Phase 1 Plan Beta DOM snapshot builder and wc-manifest runtime for MicroPython."""

import json

from webcompy._mpy_renderer._gate import JsGate, is_js_nullish
from webcompy._mpy_renderer._security import ALLOWED_PROPS, SecurityPolicyError, validate_patch_op

_SKIP_MOUNT_CHILD_IDS = ("webcompy-loading", "wc-manifest")
_REPLAY_EVENT_PROPS = (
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
_CAPTURE_TARGET_PROPS = ("value", "checked", "selectedIndex")


def _safe_str(val: object, js_mod: object, default: str = "") -> str:
    if is_js_nullish(val, js_mod):
        return default
    return str(val)


def _node_type_int(gate: JsGate, node: object) -> int:
    raw = gate.safe_get(node, "nodeType")
    if is_js_nullish(raw, gate.js_mod):
        return 0
    return int(raw)  # type: ignore[arg-type]


def _read_attr(gate: JsGate, el: object, name: str) -> str:
    raw = gate.safe_call(el, "getAttribute", (name,))
    return _safe_str(raw, gate.js_mod, "")


def _assign_snapshot_id(
    gate: JsGate,
    node: object,
    raw_wc_id: str,
    used_ids: dict,
    reserved_ids: dict,
    counter: list,
) -> str:
    cand = raw_wc_id.strip()
    if cand and cand not in used_ids:
        used_ids[cand] = True
        gate.safe_set(node, "__wcp_id", cand)
        return cand
    while True:
        nid = f"s{counter[0]}"
        counter[0] += 1
        if nid not in used_ids and nid not in reserved_ids:
            used_ids[nid] = True
            gate.safe_set(node, "__wcp_id", nid)
            return nid


def _collect_explicit_wc_ids(gate: JsGate, node: object, reserved: dict) -> None:
    if is_js_nullish(node, gate.js_mod):
        return
    if _node_type_int(gate, node) != 1:
        return
    raw_wc = _read_attr(gate, node, "data-wc-id").strip()
    if raw_wc:
        reserved[raw_wc] = True
    raw_children = gate.safe_get(node, "childNodes")
    child_len = gate.js_length(raw_children)
    for idx in range(child_len):
        child = gate.safe_get(raw_children, idx)
        _collect_explicit_wc_ids(gate, child, reserved)


def _collect_el_attrs(gate: JsGate, node: object, js_mod: object) -> tuple:
    attrs = {}
    raw_wc_id = ""
    raw_attrs = gate.safe_get(node, "attributes")
    attr_len = gate.js_length(raw_attrs)
    for idx in range(attr_len):
        attr_obj = gate.safe_get(raw_attrs, idx)
        if is_js_nullish(attr_obj, js_mod):
            continue
        a_name = _safe_str(gate.safe_get(attr_obj, "name"), js_mod, "")
        if not a_name:
            continue
        a_val = _safe_str(gate.safe_get(attr_obj, "value"), js_mod, "")
        attrs[a_name] = a_val
        if a_name == "data-wc-id":
            raw_wc_id = a_val
    return attrs, raw_wc_id


def _walk_snapshot_node(
    gate: JsGate,
    node: object,
    parent_id: str,
    nodes: dict,
    children_ids: dict,
    parent_of: dict,
    used_ids: dict,
    reserved_ids: dict,
    counter: list,
    hydration_holder: list,
    skip_service_els: bool,
    inert_ids: dict,
    mount_el: object = None,
    mount_holder: object = None,
) -> object:
    js_mod = gate.js_mod
    nt = _node_type_int(gate, node)
    if nt == 3 or nt == 8:
        nid = _assign_snapshot_id(gate, node, "", used_ids, reserved_ids, counter)
        nodes[nid] = node
        parent_of[nid] = parent_id
        data = _safe_str(gate.safe_get(node, "data"), js_mod, "")
        return {"t": nt, "id": nid, "text": data}
    if nt != 1:
        return None

    is_mount = mount_el is not None and not is_js_nullish(mount_el, js_mod) and gate.same_js(node, mount_el)
    el_id_attr = _read_attr(gate, node, "id")
    if skip_service_els and not is_mount and el_id_attr in _SKIP_MOUNT_CHILD_IDS:
        return None
    if el_id_attr == "__webcompy_data__" and hydration_holder[0] is None:
        tc = gate.safe_get(node, "textContent")
        if not is_js_nullish(tc, js_mod):
            hydration_holder[0] = str(tc)

    tag_name = _safe_str(gate.safe_get(node, "tagName"), js_mod, "div").lower()
    attrs, raw_wc_id = _collect_el_attrs(gate, node, js_mod)
    nid = _assign_snapshot_id(gate, node, raw_wc_id, used_ids, reserved_ids, counter)
    nodes[nid] = node
    parent_of[nid] = parent_id

    if tag_name == "script" or tag_name == "template":
        children_ids[nid] = []
        spec = {"t": 1, "id": nid, "tag": tag_name, "attrs": attrs, "children": []}
        if el_id_attr != "__webcompy_data__":
            spec["inert"] = True
            inert_ids[nid] = True
        return spec

    child_skip = skip_service_els or is_mount
    child_specs = []
    my_child_ids = []
    raw_children = gate.safe_get(node, "childNodes")
    child_len = gate.js_length(raw_children)
    for idx in range(child_len):
        child = gate.safe_get(raw_children, idx)
        if is_js_nullish(child, js_mod):
            continue
        spec = _walk_snapshot_node(
            gate,
            child,
            nid,
            nodes,
            children_ids,
            parent_of,
            used_ids,
            reserved_ids,
            counter,
            hydration_holder,
            child_skip,
            inert_ids,
            mount_el,
            mount_holder,
        )
        if spec is not None:
            child_specs.append(spec)
            my_child_ids.append(spec["id"])  # type: ignore[index]

    children_ids[nid] = my_child_ids
    el_spec = {"t": 1, "id": nid, "tag": tag_name, "attrs": attrs, "children": child_specs}
    if is_mount and isinstance(mount_holder, list) and mount_holder[0] is None:
        mount_holder[0] = el_spec
    return el_spec


class _LazyJsMap:
    def __init__(
        self,
        js_obj: object,
        gate: JsGate,
        initial: object = None,
        convert_list: bool = False,
    ) -> None:
        self._js_obj = js_obj
        self._gate = gate
        self._js = gate.js_mod
        self._overlay = dict(initial) if isinstance(initial, dict) else {}
        self._deleted = {}
        self._convert_list = convert_list

    def _read_backing(self, key: str) -> object:
        if self._js_obj is None:
            return None
        if isinstance(self._js_obj, dict):
            val = self._js_obj.get(key)
            if val is None:
                return None
            if self._convert_list:
                converted = list(val)
                self._overlay[key] = converted
                return converted
            return val
        raw = self._gate.safe_get(self._js_obj, key)
        if is_js_nullish(raw, self._js):
            return None
        if self._convert_list:
            if isinstance(raw, list):
                converted = list(raw)
            else:
                count = self._gate.js_length(raw)
                converted = [str(self._gate.safe_get(raw, idx)) for idx in range(count)]
            self._overlay[key] = converted
            return converted
        return raw

    def __contains__(self, key: object) -> bool:
        k = str(key)
        if k in self._overlay:
            return True
        if k in self._deleted:
            return False
        return self._read_backing(k) is not None

    def get(self, key: object, default: object = None) -> object:
        k = str(key)
        if k in self._overlay:
            return self._overlay[k]
        if k in self._deleted:
            return default
        val = self._read_backing(k)
        return default if val is None else val

    def __getitem__(self, key: object) -> object:
        k = str(key)
        if k in self._overlay:
            return self._overlay[k]
        if k in self._deleted:
            raise KeyError(k)
        val = self._read_backing(k)
        if val is None:
            raise KeyError(k)
        return val

    def __setitem__(self, key: object, value: object) -> None:
        k = str(key)
        self._deleted.pop(k, None)
        self._overlay[k] = value

    def _clear_backing(self, key: str) -> None:
        if self._js_obj is None:
            return
        if isinstance(self._js_obj, dict):
            self._js_obj.pop(key, None)
            return
        try:
            self._gate.safe_set(self._js_obj, key, None)
        except Exception:
            return

    def discard(self, key: object) -> None:
        k = str(key)
        self._overlay.pop(k, None)
        if k not in self._deleted:
            self._deleted[k] = True
            self._clear_backing(k)

    def pop(self, key: object, default: object = None) -> object:
        k = str(key)
        if k in self._overlay:
            val = self._overlay.pop(k)
            self._deleted[k] = True
            self._clear_backing(k)
            return val
        if k in self._deleted:
            return default
        val = self._read_backing(k)
        self._deleted[k] = True
        self._clear_backing(k)
        return default if val is None else val


def build_plan_beta_snapshot(
    doc: object,
    mount_selector: str = "#webcompy-app",
    gate: object = None,
    js_mod: object = None,
    win: object = None,
) -> dict:
    """Build the Plan Beta DOM snapshot and node registry in one DOM traversal.

    Walks ``document.head``, ``document.body``, and the mount subtree via JS
    ``.length`` and index access (never Python ``len()`` on proxies), preserving
    existing ``data-wc-id`` values or assigning disjoint ``"s<int>"``
    identifiers, marking ``<script>`` and ``<template>`` elements inert, and
    extracting ``#__webcompy_data__`` hydration JSON when present.

    Args:
        doc: Browser ``document`` object.
        mount_selector: CSS selector of the root mount container.
        gate: Optional pre-built :class:`JsGate` instance.
        js_mod: Optional ``js`` namespace override when building a default gate.
        win: Optional ``window`` object override for ``"__win__"`` registration.

    Returns:
        Dictionary containing ``nodes``, ``snapshot``, ``body``,
        ``head_snapshot``, ``hydration_data``, ``children_ids``, ``parent_of``,
        ``mount_id``, and ``inert_ids``.

    """
    active_gate = gate if isinstance(gate, JsGate) else JsGate(js_mod=js_mod)
    active_js = active_gate.js_mod
    win_obj = win if win is not None else active_gate.window

    fast_gate = None
    if win_obj is not None:
        raw_gate = getattr(win_obj, "__wcp_js_gate", None)
        if (
            raw_gate is not None
            and not is_js_nullish(raw_gate, active_js)
            and callable(getattr(raw_gate, "snapshotDom", None))
        ):
            fast_gate = raw_gate
    if fast_gate is not None:
        raw_res = fast_gate.snapshotDom(doc, mount_selector)
        if bool(raw_res[0]):
            js_snap = raw_res[1]
            base_nodes = {"__doc__": doc, "__win__": win_obj}
            head_el = active_gate.safe_get(doc, "head")
            if not is_js_nullish(head_el, active_js):
                base_nodes["__head__"] = head_el
            body_el = active_gate.safe_get(doc, "body")
            if not is_js_nullish(body_el, active_js):
                base_nodes["__body__"] = body_el
            hyd_val = js_snap.hydration_data
            hydration_data = None if is_js_nullish(hyd_val, active_js) else str(hyd_val)
            mid_val = js_snap.mount_id
            mount_id = None if is_js_nullish(mid_val, active_js) else str(mid_val)
            js_node_map = getattr(js_snap, "node_map", None)
            if js_node_map is not None and not is_js_nullish(js_node_map, active_js):
                nodes = _LazyJsMap(js_node_map, active_gate, initial=base_nodes)
                children_ids = _LazyJsMap(
                    getattr(js_snap, "children_ids", None),
                    active_gate,
                    convert_list=True,
                )
                parent_of = _LazyJsMap(getattr(js_snap, "parent_of", None), active_gate)
                inert_ids = _LazyJsMap(getattr(js_snap, "inert_ids", None), active_gate)
            else:
                nodes = base_nodes
                id_list = json.loads(str(js_snap.ids_json))
                refs_arr = js_snap.refs
                for idx in range(len(id_list)):
                    nodes[id_list[idx]] = refs_arr[idx]
                children_ids = json.loads(str(js_snap.children_ids_json))
                parent_of = json.loads(str(js_snap.parent_of_json))
                inert_ids = json.loads(str(js_snap.inert_ids_json))
            return {
                "nodes": nodes,
                "snapshot": js_snap.snapshot,
                "body": js_snap.body,
                "head_snapshot": js_snap.head_snapshot,
                "hydration_data": hydration_data,
                "children_ids": children_ids,
                "parent_of": parent_of,
                "mount_id": mount_id,
                "inert_ids": inert_ids,
                "_js_snap": js_snap,
            }

    nodes = {"__doc__": doc, "__win__": win_obj}
    children_ids = {"__head__": [], "__body__": []}
    parent_of = {}
    used_ids = {"__doc__": True, "__win__": True, "__head__": True, "__body__": True}
    reserved_ids = {}
    inert_ids = {}
    counter = [1]
    hydration_holder: list = [None]
    mount_holder: list = [None]

    head_el = active_gate.safe_get(doc, "head")
    if not is_js_nullish(head_el, active_js):
        nodes["__head__"] = head_el
        active_gate.safe_set(head_el, "__wcp_id", "__head__")
        _collect_explicit_wc_ids(active_gate, head_el, reserved_ids)

    body_el = active_gate.safe_get(doc, "body")
    if not is_js_nullish(body_el, active_js):
        nodes["__body__"] = body_el
        active_gate.safe_set(body_el, "__wcp_id", "__body__")
        _collect_explicit_wc_ids(active_gate, body_el, reserved_ids)

    mount_el = active_gate.safe_call(doc, "querySelector", (mount_selector,))
    if not is_js_nullish(mount_el, active_js):
        _collect_explicit_wc_ids(active_gate, mount_el, reserved_ids)

    head_snapshot = []
    if not is_js_nullish(head_el, active_js):
        head_children = active_gate.safe_get(head_el, "childNodes")
        head_len = active_gate.js_length(head_children)
        for idx in range(head_len):
            child = active_gate.safe_get(head_children, idx)
            if is_js_nullish(child, active_js):
                continue
            spec = _walk_snapshot_node(
                active_gate,
                child,
                "__head__",
                nodes,
                children_ids,
                parent_of,
                used_ids,
                reserved_ids,
                counter,
                hydration_holder,
                False,
                inert_ids,
            )
            if spec is not None:
                head_snapshot.append(spec)
                children_ids["__head__"].append(spec["id"])  # type: ignore[index]

    body_attrs = {}
    body_children = []
    if not is_js_nullish(body_el, active_js):
        body_attrs, _ = _collect_el_attrs(active_gate, body_el, active_js)
        raw_body_children = active_gate.safe_get(body_el, "childNodes")
        body_len = active_gate.js_length(raw_body_children)
        for idx in range(body_len):
            child = active_gate.safe_get(raw_body_children, idx)
            if is_js_nullish(child, active_js):
                continue
            spec = _walk_snapshot_node(
                active_gate,
                child,
                "__body__",
                nodes,
                children_ids,
                parent_of,
                used_ids,
                reserved_ids,
                counter,
                hydration_holder,
                False,
                inert_ids,
                mount_el,
                mount_holder,
            )
            if spec is not None:
                body_children.append(spec)
                children_ids["__body__"].append(spec["id"])  # type: ignore[index]

    snapshot = mount_holder[0]
    mount_id = snapshot["id"] if isinstance(snapshot, dict) else None
    if snapshot is None and not is_js_nullish(mount_el, active_js):
        snapshot = _walk_snapshot_node(
            active_gate,
            mount_el,
            "__body__",
            nodes,
            children_ids,
            parent_of,
            used_ids,
            reserved_ids,
            counter,
            hydration_holder,
            True,
            inert_ids,
            mount_el,
            mount_holder,
        )
        if isinstance(snapshot, dict):
            mount_id = snapshot["id"]
            body_children.append(snapshot)
            children_ids["__body__"].append(mount_id)

    body_spec = {
        "t": 1,
        "id": "__body__",
        "tag": "body",
        "attrs": body_attrs,
        "children": body_children,
    }

    if hydration_holder[0] is None:
        data_el = active_gate.safe_call(doc, "getElementById", ("__webcompy_data__",))
        if not is_js_nullish(data_el, active_js):
            raw_data = active_gate.safe_get(data_el, "textContent")
            if not is_js_nullish(raw_data, active_js):
                hydration_holder[0] = str(raw_data)

    return {
        "nodes": nodes,
        "snapshot": snapshot,
        "body": body_spec,
        "head_snapshot": head_snapshot,
        "hydration_data": hydration_holder[0],
        "children_ids": children_ids,
        "parent_of": parent_of,
        "mount_id": mount_id,
        "inert_ids": inert_ids,
    }


def read_wc_manifest(doc: object, gate: JsGate) -> object:
    """Parse ``<script id="wc-manifest" type="application/json">`` when present.

    Args:
        doc: Browser ``document`` object.
        gate: Active :class:`JsGate` boundary instance.

    Returns:
        Decoded manifest dictionary, or ``None`` if absent or invalid.

    """
    el = gate.safe_call(doc, "getElementById", ("wc-manifest",))
    if is_js_nullish(el, gate.js_mod):
        return None
    raw = gate.safe_get(el, "textContent")
    if is_js_nullish(raw, gate.js_mod):
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def _normalize_states(raw_states: object) -> dict:
    states = {}
    if isinstance(raw_states, dict):
        for k, v in raw_states.items():
            states[str(k)] = v
    elif isinstance(raw_states, (list, tuple)):
        for entry in raw_states:
            if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                states[str(entry[0])] = entry[1]
    return states


def _try_get(gate: JsGate, obj: object, prop: str, default: object) -> object:
    try:
        return gate.safe_get(obj, prop)
    except Exception:
        return default


def _extract_event_payload(gate: JsGate, event: object, target_el: object) -> dict:
    js_mod = gate.js_mod
    payload = {}
    for prop in _REPLAY_EVENT_PROPS:
        val = _try_get(gate, event, prop, None)
        safe_val = gate.to_json_safe(val)
        if safe_val is not None:
            payload[prop] = safe_val
    if not is_js_nullish(target_el, js_mod):
        for prop in _CAPTURE_TARGET_PROPS:
            val = _try_get(gate, target_el, prop, None)
            safe_val = gate.to_json_safe(val)
            if safe_val is not None:
                payload[prop] = safe_val
    return payload


class Phase1ManifestRuntime:
    """Immediate Phase 1 local UI state runner and Event Replay queue.

    Executes declarative ``wc-manifest`` ``local`` actions synchronously while
    Phase 2 boots, updates bound DOM elements, records ``replay`` events in an
    ordered list, and detaches cleanly once Phase 2 hydration completes.

    Args:
        doc: Browser ``document`` object.
        gate: Active :class:`JsGate` boundary instance.
        nodes: Snapshot node registry built by :func:`build_plan_beta_snapshot`.
        manifest: Optional pre-parsed manifest dict (reads ``#wc-manifest`` if ``None``).
        max_replay_events: Maximum queued pre-hydration replay interactions.

    """

    def __init__(
        self,
        doc: object,
        gate: JsGate,
        nodes: dict,
        manifest: object = None,
        max_replay_events: int = 256,
    ) -> None:
        self._doc = doc
        self._gate = gate
        self._nodes = nodes
        self._max_replay_events = max_replay_events
        parsed = manifest if isinstance(manifest, dict) else read_wc_manifest(doc, gate)
        self._manifest = parsed if isinstance(parsed, dict) else {}
        self._local_states = _normalize_states(self._manifest.get("states"))
        raw_bindings = self._manifest.get("bindings")
        self._bindings = list(raw_bindings) if isinstance(raw_bindings, (list, tuple)) else []
        raw_listeners = self._manifest.get("listeners")
        self._listener_specs = list(raw_listeners) if isinstance(raw_listeners, (list, tuple)) else []
        self._attached = []
        self._replay_queue = []
        self._detached = False

    def start(self) -> None:
        """Apply initial declarative state bindings and attach Phase 1 listeners."""
        if self._detached:
            return
        self._apply_bindings(None)
        for spec in self._listener_specs:
            if isinstance(spec, dict):
                self._attach_listener(spec)

    def _resolve_target(self, spec: dict) -> tuple:
        node_id = spec.get("node_id")
        if isinstance(node_id, str) and node_id in self._nodes:
            return node_id, self._nodes[node_id]
        selector = spec.get("selector")
        if isinstance(selector, str) and selector:
            el = self._gate.safe_call(self._doc, "querySelector", (selector,))
            if not is_js_nullish(el, self._gate.js_mod):
                raw_id = self._gate.safe_get(el, "__wcp_id")
                resolved_id = _safe_str(raw_id, self._gate.js_mod, "")
                if not resolved_id:
                    resolved_id = _read_attr(self._gate, el, "data-wc-id")
                return resolved_id, el
        return "", None

    def _safe_mutate_attr(self, el: object, target_name: str, value: object) -> None:
        try:
            validate_patch_op(["at", "__phase1__", target_name, value])
        except SecurityPolicyError:
            return
        if value is None:
            self._gate.safe_call(el, "removeAttribute", (target_name,))
        else:
            self._gate.safe_call(el, "setAttribute", (target_name, str(value)))

    def _set_element_text_preserving_node(self, el: object, out_text: str) -> None:
        js_mod = self._gate.js_mod
        child_nodes = self._gate.safe_get(el, "childNodes")
        if not is_js_nullish(child_nodes, js_mod):
            n_children = self._gate.js_length(child_nodes)
            if n_children == 1:
                only_child = self._gate.safe_get(child_nodes, 0)
                if not is_js_nullish(only_child, js_mod) and _node_type_int(self._gate, only_child) == 3:
                    cur_data = _safe_str(self._gate.safe_get(only_child, "data"), js_mod, "")
                    if cur_data != out_text:
                        self._gate.safe_set(only_child, "data", out_text)
                    return
            elif n_children == 0 and out_text == "":
                return
        self._gate.safe_set(el, "textContent", out_text)

    def _apply_bindings(self, changed_key: object) -> None:
        for binding in self._bindings:
            if not isinstance(binding, dict):
                continue
            state_key = binding.get("state")
            if not isinstance(state_key, str):
                continue
            if changed_key is not None and state_key != changed_key:
                continue
            _, el = self._resolve_target(binding)
            if el is None:
                continue
            val = self._local_states.get(state_key)
            kind = str(binding.get("kind", "attr"))
            target_name = str(binding.get("target", ""))
            has_true = "true_val" in binding
            has_false = "false_val" in binding
            if kind == "bool_attr":
                if bool(val):
                    attr_val = str(binding.get("true_val", "")) if has_true else ""
                    self._safe_mutate_attr(el, target_name, attr_val)
                else:
                    self._safe_mutate_attr(el, target_name, None)
            elif kind == "attr":
                if bool(val) and has_true:
                    self._safe_mutate_attr(el, target_name, str(binding["true_val"]))
                elif not bool(val) and has_false:
                    self._safe_mutate_attr(el, target_name, str(binding["false_val"]))
                elif val is None:
                    self._safe_mutate_attr(el, target_name, None)
                else:
                    self._safe_mutate_attr(el, target_name, str(val))
            elif kind == "class":
                if not target_name:
                    continue
                cur_cls = _read_attr(self._gate, el, "class")
                tokens = [tok for tok in cur_cls.split() if tok]
                if bool(val):
                    if target_name not in tokens:
                        tokens.append(target_name)
                else:
                    tokens = [tok for tok in tokens if tok != target_name]
                if tokens:
                    self._gate.safe_call(el, "setAttribute", ("class", " ".join(tokens)))
                else:
                    self._gate.safe_call(el, "removeAttribute", ("class",))
            elif kind == "text":
                if bool(val) and has_true:
                    out_text = str(binding["true_val"])
                elif not bool(val) and has_false:
                    out_text = str(binding["false_val"])
                else:
                    out_text = "" if val is None else str(val)
                self._set_element_text_preserving_node(el, out_text)
            elif kind == "prop" and target_name in ALLOWED_PROPS:
                self._gate.safe_set(el, target_name, val)

    def _run_local_action(self, action: object) -> object:
        if not isinstance(action, (list, tuple)) or len(action) < 2:
            return None
        op = str(action[0])
        key = str(action[1])
        if op == "toggle":
            self._local_states[key] = not bool(self._local_states.get(key))
            return key
        if op == "set" and len(action) >= 3:
            self._local_states[key] = action[2]
            return key
        return None

    def _attach_listener(self, spec: dict) -> None:
        resolved_id, el = self._resolve_target(spec)
        if el is None:
            return
        event_type = str(spec.get("event", ""))
        if not event_type:
            return
        mode = str(spec.get("mode", "replay"))
        capture = bool(spec.get("capture", False))
        prevent_default = bool(spec.get("prevent_default", False))
        stop_propagation = bool(spec.get("stop_propagation", False))
        action = spec.get("action")
        also_replay = bool(spec.get("also_replay", False))

        def _handler(event: object) -> None:
            if self._detached:
                return
            if prevent_default:
                self._gate.safe_call(event, "preventDefault", ())
            if stop_propagation:
                self._gate.safe_call(event, "stopPropagation", ())
            if mode == "local":
                changed_key = self._run_local_action(action)
                if changed_key is not None:
                    self._apply_bindings(changed_key)
                if not also_replay:
                    return
            if (mode == "replay" or also_replay) and resolved_id and len(self._replay_queue) < self._max_replay_events:
                payload = _extract_event_payload(self._gate, event, el)
                self._replay_queue.append([resolved_id, event_type, payload])

        proxy = self._gate.create_proxy(_handler)
        self._gate.safe_call(el, "addEventListener", (event_type, proxy, capture))
        self._attached.append((el, event_type, capture, proxy))

    def get_local_states(self) -> dict:
        """Return a shallow copy of current Phase 1 local state entries.

        Returns:
            Dictionary mapping state keys to their current Phase 1 values.

        """
        out = {}
        for k, v in self._local_states.items():
            out[k] = v
        return out

    def drain_replay_queue(self) -> list:
        """Return and clear all queued pre-hydration events in arrival order.

        Returns:
            Ordered list of ``[node_id, event_type, payload]`` records.

        """
        items = list(self._replay_queue)
        self._replay_queue.clear()
        return items

    def detach_all(self) -> None:
        """Detach all Phase 1 DOM event listeners and release FFI proxies."""
        if self._detached:
            return
        self._detached = True
        for el, event_type, capture, proxy in self._attached:
            self._remove_one_listener(el, event_type, capture, proxy)
        self._attached.clear()

    def _remove_one_listener(self, el: object, event_type: str, capture: bool, proxy: object) -> None:
        try:
            self._gate.safe_call(el, "removeEventListener", (event_type, proxy, capture))
        except Exception:
            self._gate.destroy_proxy(proxy)
            return
        self._gate.destroy_proxy(proxy)
