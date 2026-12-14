"""DOM security gatekeeper validating JSONL patch instructions in pure Python."""

from webcompy._mpy_renderer._gate import JsError

VALID_OPCODES = (
    "cr",
    "ct",
    "cc",
    "sp",
    "ins",
    "rm",
    "clr",
    "at",
    "pr",
    "tx",
    "on",
    "off",
    "call",
    "title",
    "nav",
    "ck",
    "st_set",
    "st_rm",
    "scroll_mode",
    "scroll_to",
    "ce_def",
    "ce_bind",
    "ce_unbind",
)
"""Tuple of all supported UI IR JSONL opcodes."""

BLOCKED_TAGS = ("script", "object", "embed", "applet", "base")
"""Lowercase HTML element tag names rejected by ``cr`` instructions."""

BLOCKED_ATTRS = ("srcdoc", "http-equiv")
"""Lowercase attribute names (in addition to ``on*``) rejected by ``at``."""

URI_ATTRS = ("href", "src", "xlink:href", "action", "formaction", "poster", "data", "background")
"""Lowercase attribute names inspected for dangerous scriptable URI schemes."""

BLOCKED_URI_PREFIXES = ("javascript:", "vbscript:", "data:text/html")
"""Disallowed normalized lowercase URI scheme prefixes."""

ALLOWED_PROPS = ("value", "checked", "disabled", "selected", "indeterminate", "selectedIndex")
"""Strict property allowlist enforced on ``pr`` instructions."""

ALLOWED_CALL_METHODS = ("focus", "blur", "click", "scrollIntoView")
"""Strict method allowlist enforced on ``call`` instructions."""

ALLOWED_NAV_MODES = ("push", "replace")
"""Supported history navigation modes enforced on ``nav`` instructions."""

RESERVED_NODE_IDS = ("__head__", "__body__", "__doc__", "__win__")
"""Reserved global node identifiers rejected as newly created node IDs."""

ALLOWED_NAMESPACES = ("svg", "math")
"""Supported foreign element namespace keys accepted by ``cr`` instructions."""


class SecurityPolicyError(JsError):
    """Exception raised when a UI IR patch operation violates the DOM security policy.

    Args:
        message: Human-readable explanation of the security violation.

    """

    def __init__(self, message: str) -> None:
        super().__init__("SecurityError", message)


def _strip_ctrl_ws(text: str) -> str:
    chars = []
    for ch in text:
        if ord(ch) > 0x20:
            chars.append(ch)
    return "".join(chars)


def _is_valid_tag_name(tag: str) -> bool:
    if not tag:
        return False
    first = ord(tag[0])
    if not (97 <= first <= 122):
        return False
    for ch in tag[1:]:
        code = ord(ch)
        is_alpha = 97 <= code <= 122
        is_digit = 48 <= code <= 57
        if not (is_alpha or is_digit or ch == "-" or ch == ":"):
            return False
    return True


def _is_unsafe_uri(value: str) -> bool:
    normalized = _strip_ctrl_ws(value).lower()
    return any(normalized.startswith(prefix) for prefix in BLOCKED_URI_PREFIXES)


def validate_patch_op(op: object) -> str:
    """Validate one decoded UI IR patch instruction against DOM security rules.

    Args:
        op: Decoded JSONL list or tuple beginning with a string opcode.

    Returns:
        Normalized opcode string when validation succeeds.

    Raises:
        SecurityPolicyError: If the operation structure, tag, attribute, URI,
            reflected property, imperative method, or navigation target is blocked.

    """
    if not isinstance(op, (list, tuple)) or len(op) < 1:
        raise SecurityPolicyError("Patch instruction must be a non-empty list")

    kind = op[0]
    if not isinstance(kind, str) or kind not in VALID_OPCODES:
        raise SecurityPolicyError(f"Unsupported or blocked opcode: {kind!r}")

    if kind == "cr":
        if len(op) < 3:
            raise SecurityPolicyError("Malformed cr instruction")
        if str(op[1]) in RESERVED_NODE_IDS:
            raise SecurityPolicyError(f"Reserved node ID cannot be created: {op[1]!r}")
        tag_lower = str(op[2]).strip().lower()
        if not _is_valid_tag_name(tag_lower):
            raise SecurityPolicyError(f"Invalid element tag name: {tag_lower!r}")
        if tag_lower in BLOCKED_TAGS:
            raise SecurityPolicyError(f"Blocked element tag: {tag_lower}")
        if len(op) >= 4 and op[3] is not None:
            ns = str(op[3])
            if ns not in ALLOWED_NAMESPACES:
                raise SecurityPolicyError(f"Unsupported element namespace: {op[3]!r}")
        return kind

    if kind == "ct" or kind == "cc":
        if len(op) < 3:
            raise SecurityPolicyError(f"Malformed {kind} instruction")
        if str(op[1]) in RESERVED_NODE_IDS:
            raise SecurityPolicyError(f"Reserved node ID cannot be created: {op[1]!r}")
        return kind

    if kind == "sp":
        if len(op) < 4:
            raise SecurityPolicyError("Malformed sp instruction")
        if str(op[2]) in RESERVED_NODE_IDS:
            raise SecurityPolicyError(f"Reserved node ID cannot be created: {op[2]!r}")
        return kind

    if kind == "at":
        if len(op) < 4:
            raise SecurityPolicyError("Malformed at instruction")
        attr_lower = _strip_ctrl_ws(str(op[2])).lower()
        if not attr_lower:
            raise SecurityPolicyError("Empty attribute name is not allowed")
        if len(attr_lower) >= 2 and attr_lower.startswith("on"):
            raise SecurityPolicyError(f"Blocked inline event handler attribute: {attr_lower}")
        if attr_lower in BLOCKED_ATTRS:
            raise SecurityPolicyError(f"Blocked attribute: {attr_lower}")
        raw_val = op[3]
        if raw_val is not None and attr_lower in URI_ATTRS and _is_unsafe_uri(str(raw_val)):
            raise SecurityPolicyError(f"Blocked unsafe URI in {attr_lower}")
        return kind

    if kind == "pr":
        if len(op) < 4:
            raise SecurityPolicyError("Malformed pr instruction")
        prop = str(op[2])
        if prop not in ALLOWED_PROPS:
            raise SecurityPolicyError(f"Blocked DOM property assignment: {prop}")
        return kind

    if kind == "on":
        if len(op) < 5:
            raise SecurityPolicyError("Malformed on instruction")
        if len(op) >= 7 and op[6] is not None:
            rules = op[6]
            if not isinstance(rules, list):
                raise SecurityPolicyError("Malformed prevent_keys in on instruction")
            for rule in rules:
                if not isinstance(rule, dict) or not isinstance(rule.get("key"), str) or not rule.get("key"):
                    raise SecurityPolicyError("Malformed prevent_keys rule in on instruction")
        return kind

    if kind == "call":
        if len(op) < 4:
            raise SecurityPolicyError("Malformed call instruction")
        method = str(op[2])
        if method not in ALLOWED_CALL_METHODS:
            raise SecurityPolicyError(f"Blocked imperative DOM call: {method}")
        return kind

    if kind == "nav":
        if len(op) < 3:
            raise SecurityPolicyError("Malformed nav instruction")
        mode = str(op[1])
        if mode not in ALLOWED_NAV_MODES:
            raise SecurityPolicyError(f"Blocked navigation mode: {mode}")
        url = str(op[2])
        if _is_unsafe_uri(url):
            raise SecurityPolicyError("Blocked unsafe navigation URI")
        return kind

    if kind == "ck":
        if len(op) < 2:
            raise SecurityPolicyError("Malformed ck instruction")
        return kind

    if kind == "st_set":
        if len(op) < 4 or str(op[1]) not in ("local", "session"):
            raise SecurityPolicyError("Malformed st_set instruction")
        return kind

    if kind == "st_rm":
        if len(op) < 3 or str(op[1]) not in ("local", "session"):
            raise SecurityPolicyError("Malformed st_rm instruction")
        return kind

    if kind == "scroll_mode":
        if len(op) < 2 or str(op[1]) != "manual":
            raise SecurityPolicyError("Blocked scroll_mode instruction")
        return kind

    if kind == "scroll_to":
        if len(op) < 5:
            raise SecurityPolicyError("Malformed scroll_to instruction")
        return kind

    if kind == "ce_def":
        if len(op) < 3:
            raise SecurityPolicyError("Malformed ce_def instruction")
        tag = str(op[1]).lower()
        if "-" not in tag or not _is_valid_tag_name(tag) or tag in BLOCKED_TAGS:
            raise SecurityPolicyError(f"Blocked custom element tag: {tag}")
        return kind

    if kind == "ce_bind":
        if len(op) < 4:
            raise SecurityPolicyError("Malformed ce_bind instruction")
        return kind

    if kind == "ce_unbind":
        if len(op) < 3:
            raise SecurityPolicyError("Malformed ce_unbind instruction")
        return kind

    return kind
