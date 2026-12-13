# Ticket 033: Reduce _cmd_assert_json cyclomatic complexity

- **ID**: ticket-033
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-13

## Goal and scope

Reduce `_cmd_assert_json` cyclomatic complexity in `testql/interpreter/_assertions.py` from 20 to at most 15 by extracting cohesive helpers without changing assertion behavior, error messages or `StepResult` fields (tracks `STARTER-008`).

## Acceptance criteria

- [x] AC-01: `_cmd_assert_json` CC probe passes at max 15 (`CC=12`).
- [x] AC-02: `testql run bench/probes/testql-STARTER-008.testql.toon.yaml --output json --quiet` passes (`4/4`).
- [x] AC-03: `pytest tests/ -k assert -q` passes (`145 passed`).

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
