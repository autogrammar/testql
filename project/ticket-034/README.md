# Ticket 034: WebSocket scenario block crashes: f-string evaluates the api_url placeholder

- **ID**: ticket-034
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-17

## Goal and scope

`UnifiedEndpointDetector._ws_block()` in `testql/detectors/unified.py`
wrote `f"  ws://${api_url:-localhost:8100}{ep.path}, connect"`. Inside an
f-string, `{api_url:-localhost:8100}` is a Python expression `api_url` with
the format spec `-localhost:8100`, so the call raised `NameError` (ruff
F821). As a result, `generate_testql_scenario()` failed for every project
with a WebSocket endpoint. The REST block writes the same placeholder
literally (`${api_url:-http://localhost:8100}`). This change escapes the
braces, so the WebSocket line now emits `${api_url:-localhost:8100}` as
intended.

## Acceptance criteria

- [x] AC-01: A scenario with a WebSocket endpoint is generated and keeps the `${api_url:-localhost:8100}` placeholder.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

## Verification

There are 2 new tests in `tests/test_unified_ws_placeholder.py`. Both fail
on the previous code with `NameError` and pass with the fix. The existing
detector tests pass: 74 tests. ruff F821 is clean for `unified.py`.
