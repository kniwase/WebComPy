"""Approach 1A JS-boundary exception gate and MicroPython FFI helpers."""

import json
import math

_JS_CALL_SRC = (
    "try { var fn = obj[prop]; return [true, fn.apply(obj, args || []), '', '']; }"
    " catch (e) { return [false, null, (e && e.name) ? String(e.name) : 'Error',"
    " (e && e.message !== undefined) ? String(e.message) : String(e)]; }"
)
_JS_SET_SRC = (
    "try { obj[prop] = val; return [true, null, '', '']; }"
    " catch (e) { return [false, null, (e && e.name) ? String(e.name) : 'Error',"
    " (e && e.message !== undefined) ? String(e.message) : String(e)]; }"
)
_JS_GET_SRC = (
    "try { return [true, obj[prop], '', '']; }"
    " catch (e) { return [false, null, (e && e.name) ? String(e.name) : 'Error',"
    " (e && e.message !== undefined) ? String(e.message) : String(e)]; }"
)
_JS_CONSTRUCT_SRC = (
    "try { return [true, Reflect.construct(ctor, args || []), '', '']; }"
    " catch (e) { return [false, null, (e && e.name) ? String(e.name) : 'Error',"
    " (e && e.message !== undefined) ? String(e.message) : String(e)]; }"
)


class JsError(Exception):
    """Python exception raised when a trapped JavaScript boundary call throws.

    Args:
        name: JavaScript error constructor name (e.g. ``InvalidCharacterError``).
        message: JavaScript error message text.

    Attributes:
        name: Error class or category name.
        message: Human-readable error message.

    """

    def __init__(self, name: str, message: str) -> None:
        self.name = str(name) if name else "Error"
        self.message = str(message)
        super().__init__(f"{self.name}: {self.message}" if self.message else self.name)


def _resolve_js(js_mod: object = None) -> object:
    if js_mod is not None:
        return js_mod
    import js  # type: ignore[import-not-found]

    return js


def is_js_nullish(value: object, js_mod: object = None, pyscript_mod: object = None) -> bool:
    """Return ``True`` when ``value`` is Python ``None``, JS ``undefined``, or JS ``null``.

    Args:
        value: Arbitrary Python or JS proxy object to test.
        js_mod: Optional ``js`` namespace override.
        pyscript_mod: Optional ``pyscript`` namespace override.

    Returns:
        ``True`` if nullish, otherwise ``False``.

    """
    if value is None:
        return True
    if isinstance(value, (str, bytes, int, float, bool, list, dict, tuple)):
        return False
    resolved = js_mod
    if resolved is None:
        try:
            resolved = _resolve_js(None)
        except ImportError:
            resolved = None
    if resolved is not None:
        undef = getattr(resolved, "undefined", None)
        if undef is not None and value is undef:
            return True
        null_obj = getattr(resolved, "null", None)
        if null_obj is not None and value is null_obj:
            return True
        try:
            win = getattr(resolved, "window", resolved)
            gate_obj = getattr(win, "__wcp_js_gate", None)
            if gate_obj is not None and gate_obj is not undef and gate_obj is not null_obj:
                is_nullish_fn = getattr(gate_obj, "isNullish", None)
                if callable(is_nullish_fn) and bool(is_nullish_fn(value)):
                    return True
        except Exception:
            gate_obj = None
    ffi = _resolve_ffi(resolved, pyscript_mod)
    if ffi is not None:
        jsnull_obj = getattr(ffi, "jsnull", None)
        if jsnull_obj is not None and value is jsnull_obj:
            return True
        is_none_fn = getattr(ffi, "is_none", None)
        if callable(is_none_fn):
            try:
                if bool(is_none_fn(value)):
                    return True
            except Exception:
                is_none_fn = None
    if type(value).__name__ in ("JsNull", "JsUndefined"):
        return True
    try:
        return str(value) == "jsnull"
    except Exception:
        return False


def _resolve_ffi(js_mod: object = None, pyscript_mod: object = None) -> object:
    if pyscript_mod is not None:
        ffi = getattr(pyscript_mod, "ffi", None)
        if ffi is not None:
            return ffi
    if js_mod is not None:
        ps = getattr(js_mod, "pyscript", None)
        if ps is not None:
            ffi = getattr(ps, "ffi", None)
            if ffi is not None:
                return ffi
    try:
        from pyscript import ffi  # type: ignore[import-not-found]

        return ffi
    except ImportError:
        return None


def _err_name(res: object) -> str:
    val = res[2]  # type: ignore[index]
    return str(val) if val is not None else "Error"


def _err_msg(res: object) -> str:
    val = res[3]  # type: ignore[index]
    return str(val) if val is not None else ""


class JsGate:
    """Explicit JavaScript ``try/catch`` boundary gate for MicroPython WASM.

    Prefers a pre-installed strict-CSP ``window.__wcp_js_gate`` helper object
    when present and falls back to four ``js.Function`` wrappers built once.

    Args:
        js_mod: Optional ``js`` namespace override (defaults to lazy ``import js``).
        pyscript_mod: Optional ``pyscript`` namespace override for FFI proxies.

    """

    def __init__(self, js_mod: object = None, pyscript_mod: object = None) -> None:
        self._js = _resolve_js(js_mod)
        self._pyscript = pyscript_mod
        self._ffi = _resolve_ffi(self._js, pyscript_mod)
        self._win = getattr(self._js, "window", self._js)
        self._call_fn = None
        self._set_fn = None
        self._get_fn = None
        self._construct_fn = None
        self._same_fn = None
        self._def_ce_fn = None
        self._get_dce_fn = None
        self._dl_fn = None
        self._clip_fn = None
        self._post_files_fn = None
        self._fallback_dce = {}
        self._using_preinstalled = False
        self._init_wrappers()

    def _init_wrappers(self) -> None:
        preinstalled = getattr(self._win, "__wcp_js_gate", None)
        if not is_js_nullish(preinstalled, self._js, self._pyscript):
            self._call_fn = preinstalled.call  # type: ignore[union-attr]
            self._set_fn = preinstalled.set  # type: ignore[union-attr]
            self._get_fn = preinstalled.get  # type: ignore[union-attr]
            self._construct_fn = preinstalled.construct  # type: ignore[union-attr]
            self._same_fn = getattr(preinstalled, "same", None)
            self._def_ce_fn = getattr(preinstalled, "defineCustomElement", None)
            self._get_dce_fn = getattr(preinstalled, "getDefinedCustomElements", None)
            self._dl_fn = getattr(preinstalled, "triggerDownload", None)
            self._clip_fn = getattr(preinstalled, "writeClipboard", None)
            self._post_files_fn = getattr(preinstalled, "postWithFiles", None)
            self._using_preinstalled = True
            return

        fn_ctor = self._js.Function  # type: ignore[attr-defined]
        self._call_fn = fn_ctor("obj", "prop", "args", _JS_CALL_SRC)
        self._set_fn = fn_ctor("obj", "prop", "val", _JS_SET_SRC)
        self._get_fn = fn_ctor("obj", "prop", _JS_GET_SRC)
        self._construct_fn = fn_ctor("ctor", "args", _JS_CONSTRUCT_SRC)

    @property
    def js_mod(self) -> object:
        """Underlying JS global namespace bound to this gate."""
        return self._js

    @property
    def window(self) -> object:
        """Browser ``window`` object bound to this gate."""
        return self._win

    @property
    def pyscript_mod(self) -> object:
        """Optional ``pyscript`` module bound to this gate."""
        if self._pyscript is not None:
            return self._pyscript
        try:
            import pyscript  # type: ignore[import-not-found]

            return pyscript
        except ImportError:
            return getattr(self._js, "pyscript", None)

    def make_js_array(self, items: object = None) -> object:
        """Convert a Python sequence into a native JS ``Array`` without kwargs.

        Args:
            items: Sequence of items, or ``None`` for an empty array.

        Returns:
            Native JS ``Array`` or Python ``list`` fallback in non-JS hosts.

        """
        arr_ctor = getattr(self._js, "Array", None)
        if arr_ctor is not None:
            new_fn = getattr(arr_ctor, "new", None)
            if callable(new_fn):
                arr = new_fn()
                if items is not None:
                    for item in items:  # type: ignore[attr-defined]
                        arr.push(item)  # type: ignore[attr-defined]
                return arr
        if items is None:
            return []
        return list(items)  # type: ignore[call-overload]

    def to_js_json(self, obj: object) -> object:
        """Serialize a Python JSON-compatible value into native JS objects via JSON.

        Args:
            obj: JSON-serializable Python value.

        Returns:
            Parsed native JS value.

        """
        json_ns = self._js.JSON  # type: ignore[attr-defined]
        return self.safe_call(json_ns, "parse", (json.dumps(obj),))

    def to_py_json(self, val: object) -> object:
        """Convert a plain JS object or array into native Python values via JSON.

        Args:
            val: Plain JS object, array, primitive, or Python value.

        Returns:
            Decoded Python value, or ``None`` if JS ``undefined`` / ``null``.

        """
        if is_js_nullish(val, self._js, self._pyscript):
            return None
        if isinstance(val, (dict, list, str, int, float, bool)):
            return val
        json_ns = getattr(self._js, "JSON", None)
        if json_ns is not None:
            try:
                raw = self.safe_call(json_ns, "stringify", (val,))
                if is_js_nullish(raw, self._js, self._pyscript):
                    return None
                return json.loads(str(raw))
            except Exception:
                return val
        return val

    def to_json_safe(self, val: object) -> object:
        """Coerce a JS or Python value into a JSON-serializable scalar or container.

        Args:
            val: Arbitrary JS proxy or Python value read from an event or DOM node.

        Returns:
            JSON-safe primitive, container, string fallback, or ``None`` if nullish
            or non-finite float.

        """
        if is_js_nullish(val, self._js, self._pyscript):
            return None
        if isinstance(val, (bool, int, str)):
            return val
        if isinstance(val, float):
            if math.isnan(val) or math.isinf(val):
                return None
            return val
        converted = self.to_py_json(val)
        if converted is None or isinstance(converted, (bool, int, str, list, dict)):
            return converted
        if isinstance(converted, float):
            if math.isnan(converted) or math.isinf(converted):
                return None
            return converted
        return str(val)

    def create_proxy(self, fn: object) -> object:
        """Create a JS callable proxy around a Python function when FFI is present.

        Args:
            fn: Python callable to expose as a JS callback.

        Returns:
            Proxy object or raw ``fn`` when no proxy helper is required.

        """
        if self._ffi is not None:
            creator = getattr(self._ffi, "create_proxy", None)
            if callable(creator):
                return creator(fn)
        return fn

    def destroy_proxy(self, proxy: object) -> None:
        """Release a JS callback proxy cleanly if it defines ``destroy``.

        Args:
            proxy: Proxy returned by :meth:`create_proxy`.

        """
        if proxy is not None and hasattr(proxy, "destroy"):
            try:
                proxy.destroy()  # type: ignore[attr-defined]
            except Exception:
                return

    def safe_call(self, obj: object, method: str, args: object = None) -> object:
        """Invoke ``obj[method](*args)`` across the Approach 1A boundary gate.

        Args:
            obj: Target JavaScript object or proxy.
            method: Method property name to invoke.
            args: Optional sequence of positional arguments.

        Returns:
            Return value produced by the JavaScript method call.

        Raises:
            JsError: If the JavaScript call throws.

        """
        assert self._call_fn is not None
        js_args = self.make_js_array(args)
        res = self._call_fn(obj, method, js_args)
        if not bool(res[0]):
            raise JsError(_err_name(res), _err_msg(res))
        return res[1]

    def safe_set(self, obj: object, prop: str, value: object) -> None:
        """Assign ``obj[prop] = value`` across the Approach 1A boundary gate.

        Args:
            obj: Target JavaScript object or proxy.
            prop: Property name to assign.
            value: Value to write.

        Raises:
            JsError: If the property assignment throws.

        """
        assert self._set_fn is not None
        res = self._set_fn(obj, prop, value)
        if not bool(res[0]):
            raise JsError(_err_name(res), _err_msg(res))

    def safe_get(self, obj: object, prop: object) -> object:
        """Read ``obj[prop]`` across the Approach 1A boundary gate.

        Args:
            obj: Target JavaScript object or proxy.
            prop: Property name or index to read.

        Returns:
            Value read from the property.

        Raises:
            JsError: If property access throws.

        """
        assert self._get_fn is not None
        res = self._get_fn(obj, prop)
        if not bool(res[0]):
            raise JsError(_err_name(res), _err_msg(res))
        return res[1]

    def safe_new(self, ctor: object, args: object = None) -> object:
        """Instantiate ``new ctor(*args)`` across the Approach 1A boundary gate.

        Args:
            ctor: JavaScript constructor function.
            args: Optional sequence of constructor arguments.

        Returns:
            Newly constructed JavaScript object.

        Raises:
            JsError: If object construction throws.

        """
        assert self._construct_fn is not None
        js_args = self.make_js_array(args)
        res = self._construct_fn(ctor, js_args)
        if not bool(res[0]):
            raise JsError(_err_name(res), _err_msg(res))
        return res[1]

    def post_message(self, port: object, message: object, transfer: object = None) -> None:
        """Post a JSON message and optional transferable handles over ``port``.

        Args:
            port: Target ``MessagePort`` or worker-like object.
            message: JSON-serializable control envelope.
            transfer: Optional sequence of transferable handles (e.g. ``MessagePort``).

        """
        js_msg = self.to_js_json(message)
        if transfer:
            js_transfer = self.make_js_array(transfer)
            self.safe_call(port, "postMessage", (js_msg, js_transfer))
            return
        self.safe_call(port, "postMessage", (js_msg,))

    def same_js(self, a: object, b: object) -> bool:
        """Compare object identity via the JS gate (``a === b``) when available.

        Args:
            a: First object or proxy reference.
            b: Second object or proxy reference.

        Returns:
            ``True`` when both references denote the same underlying object.

        """
        if self._same_fn is not None:
            return bool(self._same_fn(a, b))
        return a is b

    def define_custom_element(self, name: str, observed_attrs: list) -> bool:
        """Register a Light DOM custom element class without ``eval()``.

        Args:
            name: Hyphenated lowercase custom element tag name.
            observed_attrs: Observed HTML attribute names monitored by the element.

        Returns:
            ``True`` when newly defined, ``False`` if compatibly reused.

        Raises:
            JsError: If ``name`` already exists with incompatible metadata.

        """
        tag = str(name).lower()
        obs = [str(attr) for attr in observed_attrs]
        if self._def_ce_fn is not None:
            js_obs = self.make_js_array(obs)
            res = self._def_ce_fn(tag, js_obs)
            if not res[0]:
                raise JsError(_err_name(res), _err_msg(res))
            return bool(res[1])
        if tag in self._fallback_dce:
            if self._fallback_dce[tag] != obs:
                raise JsError("Error", f"Custom element '{tag}' is already defined with incompatible metadata")
            return False
        ce_reg = None
        try:
            ce_reg = self.safe_get(self._win, "customElements")
        except Exception:
            ce_reg = None
        if not is_js_nullish(ce_reg, self._js, self._pyscript):
            ex = self.safe_call(ce_reg, "get", (tag,))
            if not is_js_nullish(ex, self._js, self._pyscript):
                prev_obs = self.to_py_json(self.safe_get(ex, "__wcp_observed__"))
                if not isinstance(prev_obs, list) or [str(x) for x in prev_obs] != obs:
                    raise JsError(
                        "Error",
                        f"Custom element '{tag}' is already defined with incompatible metadata",
                    )
                self._fallback_dce[tag] = obs
                return False
        self._fallback_dce[tag] = obs
        return True

    def get_defined_custom_elements(self, doc: object) -> dict:
        """Inspect pre-existing custom elements and their observed attributes.

        Args:
            doc: Browser ``document`` object.

        Returns:
            Dictionary mapping lowercase tag names to attribute lists or ``None``.

        Raises:
            JsError: If invoking the host custom-element inspection gate fails.

        """
        if self._get_dce_fn is not None:
            res = self._get_dce_fn(doc)
            if not res[0]:
                raise JsError(_err_name(res), _err_msg(res))
            decoded = self.to_py_json(res[1])
            out = {}
            if isinstance(decoded, dict):
                for raw_k, raw_v in decoded.items():
                    out[str(raw_k).lower()] = [str(a) for a in raw_v] if isinstance(raw_v, list) else None
            return out
        out = {}
        for k, v in self._fallback_dce.items():
            out[k] = list(v) if v is not None else None
        if not is_js_nullish(doc, self._js, self._pyscript):
            try:
                ce_reg = self.safe_get(self._win, "customElements")
                if not is_js_nullish(ce_reg, self._js, self._pyscript):
                    els = self.safe_call(doc, "querySelectorAll", ("*",))
                    el_len = self.js_length(els)
                    for idx in range(el_len):
                        el = self.safe_get(els, idx)
                        raw_tag = self.safe_get(el, "tagName")
                        if is_js_nullish(raw_tag, self._js, self._pyscript):
                            continue
                        tag = str(raw_tag).lower()
                        if "-" in tag and tag not in out:
                            ctor = self.safe_call(ce_reg, "get", (tag,))
                            if not is_js_nullish(ctor, self._js, self._pyscript):
                                prev_obs = self.to_py_json(self.safe_get(ctor, "__wcp_observed__"))
                                out[tag] = [str(a) for a in prev_obs] if isinstance(prev_obs, list) else None
            except Exception:
                ce_reg = None
        return out

    def trigger_download(self, buf: object, filename: str, mime_type: str) -> None:
        """Trigger a browser download from a transferred ``ArrayBuffer`` or bytes object.

        Args:
            buf: Binary payload or JS ``ArrayBuffer``.
            filename: Suggested download filename for ``<a download>``.
            mime_type: MIME type for the constructed ``Blob``.

        Raises:
            JsError: If triggering the host download gate fails.

        """
        if self._dl_fn is not None:
            res = self._dl_fn(buf, filename, mime_type)
            if not res[0]:
                raise JsError(_err_name(res), _err_msg(res))
            return
        try:
            hook = self.safe_get(self._win, "__wcp_test_download")
            if callable(hook):
                hook(buf, filename, mime_type)
        except Exception:
            return

    def write_clipboard(self, text: str, on_done: object) -> None:
        """Write ``text`` to the browser clipboard and invoke ``on_done(ok, err)``.

        Args:
            text: Plain-text payload to copy.
            on_done: Callback proxy receiving ``(ok: bool, err: object)``.

        Raises:
            JsError: If invoking the host clipboard gate fails.

        """
        if self._clip_fn is not None:
            res = self._clip_fn(text, on_done)
            if not res[0]:
                raise JsError(_err_name(res), _err_msg(res))
            return
        try:
            nav = self.safe_get(self._win, "navigator")
            clip = self.safe_get(nav, "clipboard") if not is_js_nullish(nav, self._js, self._pyscript) else None
            if is_js_nullish(clip, self._js, self._pyscript):
                if callable(on_done):
                    on_done(False, "Clipboard API unavailable")
                return
            promise = self.safe_call(clip, "writeText", (str(text),))
            then_fn = None
            try:
                then_fn = self.safe_get(promise, "then")
            except Exception:
                then_fn = None
            if callable(then_fn):
                cbs: list = [None, None]

                def _cleanup_cbs() -> None:
                    for proxy in cbs:
                        if proxy is not None:
                            self.destroy_proxy(proxy)
                    cbs[0] = None
                    cbs[1] = None

                def _on_ok(_v: object = None) -> None:
                    _cleanup_cbs()
                    if callable(on_done):
                        on_done(True, None)

                def _on_err(err: object = None) -> None:
                    _cleanup_cbs()
                    if callable(on_done):
                        on_done(False, str(err))

                cbs[0] = self.create_proxy(_on_ok)
                cbs[1] = self.create_proxy(_on_err)
                self.safe_call(promise, "then", (cbs[0], cbs[1]))
            elif callable(on_done):
                on_done(True, None)
        except Exception as exc:
            if callable(on_done):
                on_done(False, str(exc))

    def post_message_with_files(self, port: object, message: dict, raw_files: object) -> None:
        """Deliver an ``ev`` message over ``port`` preserving JS ``File`` handles.

        Args:
            port: Target ``MessagePort``.
            message: JSON-serializable event envelope containing an ``"ev"`` dict.
            raw_files: JS ``FileList``/array or Python file list attached onto ``ev.files``.

        Raises:
            JsError: If posting the message through the host file-forwarding gate fails.

        """
        js_msg = self.to_js_json(message)
        if self._post_files_fn is not None:
            res = self._post_files_fn(port, js_msg, raw_files)
            if not res[0]:
                raise JsError(_err_name(res), _err_msg(res))
            return
        if isinstance(raw_files, (list, tuple)):
            extracted = list(raw_files)
        else:
            count = self.js_length(raw_files)
            extracted = [self.safe_get(raw_files, idx) for idx in range(count)]
        if isinstance(js_msg, dict):
            ev_dict = js_msg.get("ev")
            if isinstance(ev_dict, dict):
                ev_dict["files"] = extracted
        else:
            ev_js = self.safe_get(js_msg, "ev")
            if not is_js_nullish(ev_js, self._js, self._pyscript):
                self.safe_set(ev_js, "files", self.make_js_array(extracted))
        self.safe_call(port, "postMessage", (js_msg,))

    def js_length(self, collection: object) -> int:
        """Read ``int(collection.length)`` safely without calling Python ``len()``.

        Args:
            collection: JS array, ``NodeList``, ``HTMLCollection``, or ``NamedNodeMap``.

        Returns:
            Integer length of the JS collection.

        """
        if is_js_nullish(collection, self._js, self._pyscript):
            return 0
        raw = self.safe_get(collection, "length")
        if is_js_nullish(raw, self._js, self._pyscript):
            return 0
        return int(raw)  # type: ignore[arg-type]

    def install_global_error_hooks(self, on_error: object = None) -> object:
        """Attach global ``error`` and ``unhandledrejection`` listeners on ``window``.

        Args:
            on_error: Optional callback receiving ``(kind, message)`` tuples.

        Returns:
            Idempotent cleanup callable detaching listeners and destroying proxies.

        """
        proxies = []

        def _on_window_error(event: object) -> None:
            msg = self.safe_get(event, "message")
            text = "Uncaught window error" if is_js_nullish(msg, self._js, self._pyscript) else str(msg)
            if callable(on_error):
                on_error("error", text)

        def _on_unhandled_rejection(event: object) -> None:
            reason = self.safe_get(event, "reason")
            text = "Unhandled promise rejection" if is_js_nullish(reason, self._js, self._pyscript) else str(reason)
            if callable(on_error):
                on_error("unhandledrejection", text)

        err_proxy = self.create_proxy(_on_window_error)
        rej_proxy = self.create_proxy(_on_unhandled_rejection)
        proxies.append(("error", err_proxy))
        proxies.append(("unhandledrejection", rej_proxy))

        self.safe_call(self._win, "addEventListener", ("error", err_proxy))
        self.safe_call(self._win, "addEventListener", ("unhandledrejection", rej_proxy))

        cleaned = [False]

        def _cleanup() -> None:
            if cleaned[0]:
                return
            cleaned[0] = True
            for ev_name, proxy in proxies:
                self._detach_window_listener(ev_name, proxy)
            proxies.clear()

        return _cleanup

    def _detach_window_listener(self, ev_name: str, proxy) -> None:
        try:
            self.safe_call(self._win, "removeEventListener", (ev_name, proxy))
        except Exception:
            self.destroy_proxy(proxy)
            return
        self.destroy_proxy(proxy)


def safe_call(gate: JsGate, obj: object, method: str, args: object = None) -> object:
    """Invoke ``obj[method](*args)`` via ``gate``.

    Args:
        gate: Active :class:`JsGate` boundary instance.
        obj: Target JS object.
        method: Method name to invoke.
        args: Optional positional argument sequence.

    Returns:
        Result of the JS call.

    """
    return gate.safe_call(obj, method, args)


def safe_set(gate: JsGate, obj: object, prop: str, value: object) -> None:
    """Assign ``obj[prop] = value`` via ``gate``.

    Args:
        gate: Active :class:`JsGate` boundary instance.
        obj: Target JS object.
        prop: Property name.
        value: Assigned value.

    """
    gate.safe_set(obj, prop, value)


def safe_get(gate: JsGate, obj: object, prop: object) -> object:
    """Read ``obj[prop]`` via ``gate``.

    Args:
        gate: Active :class:`JsGate` boundary instance.
        obj: Target JS object.
        prop: Property name or index.

    Returns:
        Property value read from JS.

    """
    return gate.safe_get(obj, prop)


def safe_new(gate: JsGate, ctor: object, args: object = None) -> object:
    """Instantiate ``ctor(*args)`` via ``gate``.

    Args:
        gate: Active :class:`JsGate` boundary instance.
        ctor: JS constructor object.
        args: Optional constructor argument sequence.

    Returns:
        Constructed JS instance.

    """
    return gate.safe_new(ctor, args)
