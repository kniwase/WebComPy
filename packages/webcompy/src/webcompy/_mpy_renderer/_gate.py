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
    resolved = js_mod
    if resolved is None:
        try:
            resolved = _resolve_js(None)
        except ImportError:
            return False
    undef = getattr(resolved, "undefined", None)
    if undef is not None and value is undef:
        return True
    ffi = _resolve_ffi(resolved, pyscript_mod)
    if ffi is not None:
        is_none_fn = getattr(ffi, "is_none", None)
        if callable(is_none_fn):
            try:
                return bool(is_none_fn(value))
            except Exception:
                return False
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
        self._using_preinstalled = False
        self._init_wrappers()

    def _init_wrappers(self) -> None:
        preinstalled = getattr(self._win, "__wcp_js_gate", None)
        if not is_js_nullish(preinstalled, self._js, self._pyscript):
            self._call_fn = preinstalled.call  # type: ignore[union-attr]
            self._set_fn = preinstalled.set  # type: ignore[union-attr]
            self._get_fn = preinstalled.get  # type: ignore[union-attr]
            self._construct_fn = preinstalled.construct  # type: ignore[union-attr]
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
