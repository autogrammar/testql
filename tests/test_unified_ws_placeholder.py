"""The WebSocket scenario block keeps the ${api_url} placeholder literal (ruff F821)."""

from pathlib import Path

from testql.detectors.models import EndpointInfo
from testql.detectors.unified import UnifiedEndpointDetector


def _endpoint(path: str, endpoint_type: str) -> EndpointInfo:
    return EndpointInfo(
        path=path,
        method="GET",
        source_file=Path("app.py"),
        line_number=1,
        endpoint_type=endpoint_type,
        framework="fastapi",
    )


def test_ws_block_writes_the_placeholder_literally(tmp_path):
    detector = UnifiedEndpointDetector(tmp_path)

    lines = detector._ws_block([_endpoint("/ws/events", "websocket")])

    assert "  ws://${api_url:-localhost:8100}/ws/events, connect" in lines


def test_scenario_with_websocket_endpoint_is_generated(tmp_path):
    detector = UnifiedEndpointDetector(tmp_path)
    detector.all_endpoints = [_endpoint("/health", "rest"), _endpoint("/ws/events", "websocket")]

    scenario = detector.generate_testql_scenario()

    assert "WEBSOCKET[1]{url, action}:" in scenario
    assert "${api_url:-localhost:8100}/ws/events" in scenario
