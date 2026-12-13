"""Built-in reserved executor worker and callable/payload serialization helpers."""

from __future__ import annotations

import asyncio
import dataclasses
import functools
import importlib
import inspect
import pickle
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID

from webcompy.exception import WebComPyException
from webcompy.hydration._transfer_meta import _escape_token, _resolve_segments
from webcompy.rpc._errors import INTERNAL_ERROR, RpcError
from webcompy.rpc._registry import ProcedureInfo
from webcompy.worker._definition import EXECUTOR_WORKER_NAME, WebWorker

EXEC_CALLABLE_METHOD = "_webcompy.exec_callable"


@dataclass
class _ExecRequest:
    module: str
    qualname: str
    serializer: str
    args: Any = None
    kwargs: Any = None
    args_dc_types: dict[str, list[str]] | None = None
    kwargs_dc_types: dict[str, list[str]] | None = None
    payload: Any = None


@dataclass
class _ExecResponse:
    ok: bool
    serializer: str
    result: Any = None
    dc_types: dict[str, list[str]] | None = None
    exc_type: str | None = None
    exc_message: str | None = None
    exc_traceback: str | None = None


def _validate_dotted_identifier(value: str, label: str) -> None:
    parts = value.split(".")
    if not parts or not all(part.isidentifier() for part in parts):
        raise TypeError(f"{label} {value!r} must consist of valid Python identifiers")


def _validate_callable_target(fn: Any) -> tuple[str, str]:
    if not callable(fn):
        raise TypeError(f"Expected a callable object, got {type(fn).__name__}")

    if inspect.ismethod(fn):
        owner = fn.__self__
        if not isinstance(owner, type):
            raise TypeError(
                "Bound instance methods cannot be submitted to WorkerPoolExecutor; "
                "pass a top-level function, staticmethod, or classmethod"
            )
        module = getattr(owner, "__module__", None)
        owner_qual = getattr(owner, "__qualname__", None)
        func_name = getattr(fn.__func__, "__name__", None)
        if not isinstance(module, str) or not module:
            raise TypeError(f"Callable {fn!r} has no valid __module__")
        if module == "__main__":
            raise TypeError(f"Callable {owner_qual!r} defined in '__main__' cannot be imported in a worker")
        if not isinstance(owner_qual, str) or not owner_qual:
            raise TypeError(f"Callable {fn!r} has no valid __qualname__")
        if "<locals>" in owner_qual or "<lambda>" in owner_qual:
            raise TypeError(f"Local or lambda class {owner_qual!r} cannot be imported in a worker")
        if not isinstance(func_name, str) or not func_name or not func_name.isidentifier():
            raise TypeError(f"Classmethod {fn!r} has no valid method name")
        qualname = f"{owner_qual}.{func_name}"
        _validate_dotted_identifier(module, "__module__")
        _validate_dotted_identifier(qualname, "__qualname__")
        return module, qualname

    module = getattr(fn, "__module__", None)
    qualname = getattr(fn, "__qualname__", None)
    if not isinstance(module, str) or not module:
        raise TypeError(f"Callable {fn!r} has no valid __module__")
    if module == "__main__":
        raise TypeError(f"Callable {qualname or fn!r} defined in '__main__' cannot be imported in a worker")
    if not isinstance(qualname, str) or not qualname:
        raise TypeError(f"Callable {fn!r} has no valid __qualname__")
    if "<locals>" in qualname or "<lambda>" in qualname:
        raise TypeError(f"Local or lambda callable {qualname!r} cannot be imported in a worker")
    _validate_dotted_identifier(module, "__module__")
    _validate_dotted_identifier(qualname, "__qualname__")
    return module, qualname


def _validate_and_unwrap_callable(fn: Any) -> tuple[str, str, tuple[Any, ...], dict[str, Any]]:
    partials: list[functools.partial[Any]] = []
    cur: Any = fn
    while isinstance(cur, functools.partial):
        partials.append(cur)
        cur = cur.func

    module, qualname = _validate_callable_target(cur)

    bound_args: list[Any] = []
    bound_kwargs: dict[str, Any] = {}
    for p in reversed(partials):
        if p.args:
            bound_args.extend(p.args)
        if p.keywords:
            bound_kwargs.update(p.keywords)
    return module, qualname, tuple(bound_args), bound_kwargs


def _resolve_qualname(module_name: str, qualname: str) -> Any:
    _validate_dotted_identifier(module_name, "module")
    _validate_dotted_identifier(qualname, "qualname")
    mod = importlib.import_module(module_name)
    target: Any = mod
    for part in qualname.split("."):
        target = getattr(target, part)
    return target


def _prepare_codec_value(
    value: Any,
    *,
    path: str,
    dc_types: dict[str, list[str]],
    _seen: set[int],
    _in_set: bool = False,
) -> Any:
    if value is None or (isinstance(value, (bool, int, float, str)) and not isinstance(value, Enum)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return value
    if isinstance(value, (datetime, date, time, Decimal, Path, UUID, Enum)):
        return value

    obj_id = id(value)
    if obj_id in _seen:
        raise WebComPyException(f"Circular reference detected while preparing worker payload at {path or '/'!r}")
    _seen.add(obj_id)
    try:
        if isinstance(value, dict):
            return {
                k: _prepare_codec_value(
                    v,
                    path=f"{path}/{_escape_token(str(k))}",
                    dc_types=dc_types,
                    _seen=_seen,
                    _in_set=_in_set,
                )
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [
                _prepare_codec_value(
                    v,
                    path=f"{path}/{i}",
                    dc_types=dc_types,
                    _seen=_seen,
                    _in_set=_in_set,
                )
                for i, v in enumerate(value)
            ]
        if isinstance(value, tuple):
            return tuple(
                _prepare_codec_value(
                    v,
                    path=f"{path}/{i}",
                    dc_types=dc_types,
                    _seen=_seen,
                    _in_set=_in_set,
                )
                for i, v in enumerate(value)
            )
        if isinstance(value, (set, frozenset)):
            cls = type(value)
            return cls(
                _prepare_codec_value(
                    v,
                    path=f"{path}/{i}",
                    dc_types=dc_types,
                    _seen=_seen,
                    _in_set=True,
                )
                for i, v in enumerate(value)
            )
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            if _in_set:
                raise TypeError("Dataclass instances inside sets or frozensets require serializer='pickle'")
            cls = type(value)
            cls_mod = getattr(cls, "__module__", None)
            cls_qual = getattr(cls, "__qualname__", None)
            if (
                not isinstance(cls_mod, str)
                or not cls_mod
                or cls_mod == "__main__"
                or not isinstance(cls_qual, str)
                or not cls_qual
                or "<locals>" in cls_qual
            ):
                raise TypeError(
                    f"Dataclass {cls.__name__!r} at {path or '/'!r} is not module-importable; "
                    "define it at module top level or use serializer='pickle'"
                )
            _validate_dotted_identifier(cls_mod, "__module__")
            _validate_dotted_identifier(cls_qual, "__qualname__")
            dc_types[path] = [cls_mod, cls_qual]
            return {
                f.name: _prepare_codec_value(
                    getattr(value, f.name),
                    path=f"{path}/{_escape_token(f.name)}",
                    dc_types=dc_types,
                    _seen=_seen,
                    _in_set=_in_set,
                )
                for f in dataclasses.fields(value)
            }
        model_dump = getattr(value, "model_dump", None)
        if callable(model_dump):
            return _prepare_codec_value(
                model_dump(),
                path=path,
                dc_types=dc_types,
                _seen=_seen,
                _in_set=_in_set,
            )
        raise TypeError(
            f"Unsupported type {type(value).__name__!r} at {path or '/'!r} for serializer='codec'; "
            "use serializer='pickle' or a dataclass"
        )
    finally:
        _seen.discard(obj_id)


def _instantiate_dataclass(mod_name: str, qualname: str, raw_fields: Any) -> Any:
    cls = _resolve_qualname(mod_name, qualname)
    if not (dataclasses.is_dataclass(cls) and isinstance(cls, type)):
        raise TypeError(f"{mod_name}:{qualname} is not a dataclass type")
    if not isinstance(raw_fields, Mapping):
        raise TypeError(f"Expected mapping for dataclass {cls.__name__}, got {type(raw_fields).__name__}")
    init_kwargs: dict[str, Any] = {}
    post_set: list[tuple[str, Any]] = []
    for f in dataclasses.fields(cls):
        if f.name not in raw_fields:
            continue
        if f.init:
            init_kwargs[f.name] = raw_fields[f.name]
        else:
            post_set.append((f.name, raw_fields[f.name]))
    instance = cls(**init_kwargs)
    for name, val in post_set:
        object.__setattr__(instance, name, val)
    return instance


def _replace_at_dc_pointer(
    node: Any,
    segments: list[str],
    mod_name: str,
    qualname: str,
    *,
    path: str,
) -> Any:
    if not segments:
        return _instantiate_dataclass(mod_name, qualname, node)
    head, *rest = segments
    if isinstance(node, dict):
        if head not in node:
            raise ValueError(f"Dataclass marker path {path!r} key {head!r} not found")
        updated = dict(node)
        updated[head] = _replace_at_dc_pointer(node[head], rest, mod_name, qualname, path=path)
        return updated
    if isinstance(node, list):
        if not head.isdigit():
            raise ValueError(f"Dataclass marker path {path!r} expected list index, got {head!r}")
        idx = int(head)
        if idx >= len(node):
            raise ValueError(f"Dataclass marker path {path!r} index {idx} out of range")
        updated_list = list(node)
        updated_list[idx] = _replace_at_dc_pointer(node[idx], rest, mod_name, qualname, path=path)
        return updated_list
    if isinstance(node, tuple):
        if not head.isdigit():
            raise ValueError(f"Dataclass marker path {path!r} expected tuple index, got {head!r}")
        idx = int(head)
        if idx >= len(node):
            raise ValueError(f"Dataclass marker path {path!r} index {idx} out of range")
        updated_tuple = list(node)
        updated_tuple[idx] = _replace_at_dc_pointer(node[idx], rest, mod_name, qualname, path=path)
        return tuple(updated_tuple)
    raise ValueError(f"Dataclass marker path {path!r} cannot traverse {type(node).__name__}")


def _reconstruct_dataclasses(value: Any, dc_types: Mapping[str, Sequence[str]] | None) -> Any:
    if not dc_types:
        return value
    result = value
    parsed = [(path, _resolve_segments(path), spec) for path, spec in dc_types.items()]
    parsed.sort(key=lambda item: (len(item[1]), len(item[0])), reverse=True)
    for path, segments, spec in parsed:
        if len(spec) != 2:
            raise ValueError(f"Malformed dataclass descriptor at {path!r}: expected [module, qualname]")
        mod_name, qualname = spec
        result = _replace_at_dc_pointer(result, segments, mod_name, qualname, path=path)
    return result


def _encode_exec_request(
    module: str,
    qualname: str,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    *,
    serializer: str,
) -> _ExecRequest:
    if serializer == "pickle":
        payload = pickle.dumps((list(args), kwargs), protocol=pickle.HIGHEST_PROTOCOL)
        return _ExecRequest(
            module=module,
            qualname=qualname,
            serializer="pickle",
            payload=payload,
        )
    if serializer == "codec":
        args_dc_types: dict[str, list[str]] = {}
        kwargs_dc_types: dict[str, list[str]] = {}
        seen_args: set[int] = set()
        seen_kwargs: set[int] = set()
        prepared_args = _prepare_codec_value(list(args), path="", dc_types=args_dc_types, _seen=seen_args)
        prepared_kwargs = _prepare_codec_value(dict(kwargs), path="", dc_types=kwargs_dc_types, _seen=seen_kwargs)
        return _ExecRequest(
            module=module,
            qualname=qualname,
            serializer="codec",
            args=prepared_args,
            kwargs=prepared_kwargs,
            args_dc_types=args_dc_types or None,
            kwargs_dc_types=kwargs_dc_types or None,
        )
    raise ValueError(f"Unsupported serializer {serializer!r}; expected 'codec' or 'pickle'")


def _decode_exec_response(resp: _ExecResponse) -> Any:
    if resp.serializer == "pickle":
        if not isinstance(resp.result, (bytes, bytearray, memoryview)):
            raise RpcError(INTERNAL_ERROR, "Malformed pickled executor response payload")
        return pickle.loads(resp.result)
    if resp.serializer == "codec":
        return _reconstruct_dataclasses(resp.result, resp.dc_types)
    raise RpcError(INTERNAL_ERROR, f"Unsupported executor response serializer {resp.serializer!r}")


async def _exec_callable(req: _ExecRequest) -> _ExecResponse:
    serializer = req.serializer
    if serializer not in ("codec", "pickle"):
        return _ExecResponse(
            ok=False,
            serializer=serializer,
            exc_type="ValueError",
            exc_message=f"Unsupported serializer {serializer!r}",
            exc_traceback="",
        )
    try:
        try:
            target = _resolve_qualname(req.module, req.qualname)
        except Exception as exc:
            return _ExecResponse(
                ok=False,
                serializer=serializer,
                exc_type=type(exc).__qualname__,
                exc_message=f"Failed to resolve {req.module}:{req.qualname}: {exc}",
                exc_traceback=traceback.format_exc(),
            )

        if serializer == "pickle":
            if not isinstance(req.payload, (bytes, bytearray, memoryview)):
                raise ValueError("Missing pickled payload bytes for executor call")
            call_args, call_kwargs = pickle.loads(req.payload)
        else:
            raw_args = [] if req.args is None else req.args
            raw_kwargs = {} if req.kwargs is None else req.kwargs
            call_args = _reconstruct_dataclasses(raw_args, req.args_dc_types)
            call_kwargs = _reconstruct_dataclasses(raw_kwargs, req.kwargs_dc_types)

        ret = target(*call_args, **call_kwargs)
        if inspect.isawaitable(ret):
            ret = await ret

        if serializer == "pickle":
            encoded_ret = pickle.dumps(ret, protocol=pickle.HIGHEST_PROTOCOL)
            return _ExecResponse(ok=True, serializer="pickle", result=encoded_ret)

        dc_types: dict[str, list[str]] = {}
        prepared_ret = _prepare_codec_value(ret, path="", dc_types=dc_types, _seen=set())
        return _ExecResponse(
            ok=True,
            serializer="codec",
            result=prepared_ret,
            dc_types=dc_types or None,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        return _ExecResponse(
            ok=False,
            serializer=serializer,
            exc_type=type(exc).__qualname__,
            exc_message=str(exc),
            exc_traceback=traceback.format_exc(),
        )


executor_worker = WebWorker(
    EXECUTOR_WORKER_NAME,
    entrypoint="webcompy.worker._executor_worker:executor_worker",
    inherit_config=True,
)
executor_worker.rpc._procedures[EXEC_CALLABLE_METHOD] = ProcedureInfo(
    name=EXEC_CALLABLE_METHOD,
    func=_exec_callable,
    param_schemas={"req": _ExecRequest},
    param_order=["req"],
    required=frozenset({"req"}),
    result_schema=_ExecResponse,
    is_async=True,
    is_streaming=False,
)

__all__ = [
    "EXECUTOR_WORKER_NAME",
    "EXEC_CALLABLE_METHOD",
    "executor_worker",
]
