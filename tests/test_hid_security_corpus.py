#!/usr/bin/env python3
"""Tests for portable HID descriptor & security regression corpus (TEST-003 / STARTER-025)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from testql.hid_security_corpus import (  # noqa: E402
    CORPUS_SCHEMA,
    build_corpus,
    evaluate_descriptor_hex,
    evaluate_security_input,
)


def test_corpus_is_deterministic_and_all_vectors_match_expectations() -> None:
    c1 = build_corpus()
    c2 = build_corpus()
    assert c1["schema"] == CORPUS_SCHEMA
    assert c1["corpus_sha256"] == c2["corpus_sha256"]
    assert c1["count"] == len(c1["vectors"]) >= 12

    for vec in c1["vectors"]:
        expected = vec["expect"] == "accept"
        if vec["kind"] == "descriptor":
            actual = evaluate_descriptor_hex(vec["hex"])
        else:
            actual = evaluate_security_input(vec["kind"], vec["input"])
        assert actual is expected, f"Vector {vec['id']} ({vec['label']}) expected {expected}, got {actual}"


if __name__ == "__main__":
    test_corpus_is_deterministic_and_all_vectors_match_expectations()
    print("PASS autogrammar/testql portable HID descriptor & security regression corpus verified")
