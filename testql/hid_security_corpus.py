"""Portable HID descriptor & security regression corpus for cross-project testing (TEST-003 / STARTER-025)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

CORPUS_SCHEMA = "autogrammar.testql.hid-security-corpus/v1"

HID_DESCRIPTOR_VECTORS: tuple[dict[str, Any], ...] = (
    {"id": "HID-DESC-01", "kind": "descriptor", "expect": "accept", "label": "Boot keyboard application collection", "hex": "05010906a101c0"},
    {"id": "HID-DESC-02", "kind": "descriptor", "expect": "accept", "label": "Generic desktop mouse", "hex": "05010902a101c0"},
    {"id": "HID-DESC-03", "kind": "descriptor", "expect": "accept", "label": "Consumer control media keys", "hex": "050c0901a101c0"},
    {"id": "HID-DESC-04", "kind": "descriptor", "expect": "reject", "label": "Vendor-only usage page 0xFF00", "hex": "0600ff0901a101c0"},
    {"id": "HID-DESC-05", "kind": "descriptor", "expect": "reject", "label": "Unbalanced open collection", "hex": "05010906a101"},
    {"id": "HID-DESC-06", "kind": "descriptor", "expect": "reject", "label": "Long item prefix 0xFE forbidden", "hex": "fe020001"},
    {"id": "HID-DESC-07", "kind": "descriptor", "expect": "reject", "label": "Truncated item payload", "hex": "050109"},
)

SECURITY_REGRESSION_VECTORS: tuple[dict[str, Any], ...] = (
    {"id": "SEC-REG-01", "kind": "uri", "expect": "reject", "label": "javascript: scheme injection", "input": "javascript:alert(1)"},
    {"id": "SEC-REG-02", "kind": "uri", "expect": "reject", "label": "percent-encoded traversal", "input": "hid://device/%2e%2e/admin"},
    {"id": "SEC-REG-03", "kind": "param", "expect": "reject", "label": "prototype pollution key", "input": "__proto__"},
    {"id": "SEC-REG-04", "kind": "param", "expect": "reject", "label": "NUL byte in device name", "input": "MX\x00Master"},
    {"id": "SEC-REG-05", "kind": "uri", "expect": "accept", "label": "canonical HID device URI", "input": "hid://device/mx-master-3s"},
)


def build_corpus() -> dict[str, Any]:
    vectors = list(HID_DESCRIPTOR_VECTORS) + list(SECURITY_REGRESSION_VECTORS)
    body = {
        "schema": CORPUS_SCHEMA,
        "count": len(vectors),
        "vectors": vectors,
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {**body, "corpus_sha256": hashlib.sha256(raw).hexdigest()}


def evaluate_descriptor_hex(hex_str: str) -> bool:
    """Reference fail-closed HID application collection validator."""
    try:
        data = bytes.fromhex(hex_str)
    except ValueError:
        return False
    if not data or len(data) > 4096:
        return False
    page = 0
    usage = 0
    has_usage = False
    depth = 0
    found_supported = False
    found_unsupported = False
    p = 0
    while p < len(data):
        pre = data[p]
        p += 1
        if pre == 0xFE:
            return False
        sz = pre & 3
        if sz == 3:
            sz = 4
        if p + sz > len(data):
            return False
        v = int.from_bytes(data[p : p + sz], "little")
        p += sz
        typ = (pre >> 2) & 3
        tag = pre >> 4
        if typ == 1 and tag == 0:
            page = v & 0xFFFF
        elif typ == 2 and tag == 0:
            usage = v & 0xFFFF
            if sz == 4:
                page = (v >> 16) & 0xFFFF
            has_usage = True
        elif typ == 0:
            if tag == 10:
                if depth >= 8:
                    return False
                if v == 1:
                    if has_usage and ((page == 0x01 and usage in (0x02, 0x06, 0x07)) or (page == 0x0C and usage == 0x01)):
                        found_supported = True
                    else:
                        found_unsupported = True
                depth += 1
            elif tag == 12:
                if depth <= 0:
                    return False
                depth -= 1
            has_usage = False
    return depth == 0 and found_supported and not found_unsupported


def evaluate_security_input(kind: str, value: str) -> bool:
    """Reference fail-closed security input validator."""
    if "\x00" in value:
        return False
    if kind == "param":
        return value not in ("__proto__", "constructor", "prototype") and len(value) <= 64
    if kind == "uri":
        lower = value.lower()
        if any(lower.startswith(bad) for bad in ("javascript:", "data:", "vbscript:")):
            return False
        if "%2e" in lower or ".." in value:
            return False
        return lower.startswith("hid://")
    return False
