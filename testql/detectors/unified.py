"""Unified endpoint detector that orchestrates all specialized detectors."""

from __future__ import annotations

import urllib.request
import urllib.error
from pathlib import Path

from .models import EndpointInfo
from .fastapi_detector import FastAPIDetector
from .flask_detector import FlaskDetector
from .django_detector import DjangoDetector
from .express_detector import ExpressDetector
from .openapi_detector import OpenAPIDetector
from .graphql_detector import GraphQLDetector
from .websocket_detector import WebSocketDetector
from .test_detector import TestEndpointDetector
from .config_detector import ConfigEndpointDetector


class UnifiedEndpointDetector:
    """Unified detector that runs all specialized detectors."""

    DETECTORS = [
        FastAPIDetector,
        FlaskDetector,
        DjangoDetector,
        ExpressDetector,
        OpenAPIDetector,
        GraphQLDetector,
        WebSocketDetector,
        TestEndpointDetector,
        ConfigEndpointDetector,
    ]

    def __init__(self, project_path: str | Path, base_url: str = "http://localhost:8100"):
        self.project_path = Path(project_path)
        self.base_url = base_url
        self.all_endpoints: list[EndpointInfo] = []
        self.detectors_used: list[str] = []
        self.valid_endpoints: list[EndpointInfo] = []
        self.invalid_endpoints: list[dict] = []

    def detect_all(self) -> list[EndpointInfo]:
        """Run all detectors and merge results."""
        self.all_endpoints = []
        self.detectors_used = []

        for detector_class in self.DETECTORS:
            try:
                detector = detector_class(self.project_path)
                endpoints = detector.detect()
                if endpoints:
                    self.detectors_used.append(detector_class.__name__)
                    self.all_endpoints.extend(endpoints)
            except Exception as e:
                print(f"Detector {detector_class.__name__} failed: {e}")
                continue

        self.all_endpoints = self._deduplicate_endpoints(self.all_endpoints)
        return self.all_endpoints

    def validate_endpoints(self, endpoints: list[EndpointInfo], timeout: int = 5) -> tuple[list[EndpointInfo], list[dict]]:
        """Validate endpoints by attempting to connect to them.

        Returns (valid_endpoints, invalid_endpoints).
        """
        valid: list[EndpointInfo] = []
        invalid: list[dict] = []

        for ep in endpoints:
            if ep.endpoint_type != "rest":
                # Skip non-REST endpoints for validation
                valid.append(ep)
                continue

            url = f"{self.base_url}{ep.path}"
            try:
                req = urllib.request.Request(url, method=ep.method.upper())
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status < 500:
                        valid.append(ep)
                    else:
                        invalid.append({
                            "endpoint": ep,
                            "url": url,
                            "status": resp.status,
                            "reason": "Server error (5xx)"
                        })
            except urllib.error.HTTPError as e:
                if e.code in (404, 405):
                    invalid.append({
                        "endpoint": ep,
                        "url": url,
                        "status": e.code,
                        "reason": "Not found or method not allowed"
                    })
                elif e.code < 500:
                    # 4xx errors might be expected (auth required, etc.)
                    valid.append(ep)
                else:
                    invalid.append({
                        "endpoint": ep,
                        "url": url,
                        "status": e.code,
                        "reason": "Server error"
                    })
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                invalid.append({
                    "endpoint": ep,
                    "url": url,
                    "status": None,
                    "reason": f"Connection error: {e}"
                })
            except Exception as e:
                invalid.append({
                    "endpoint": ep,
                    "url": url,
                    "status": None,
                    "reason": f"Unexpected error: {e}"
                })

        return valid, invalid

    def detect_and_validate(self, validate: bool = True) -> list[EndpointInfo]:
        """Detect all endpoints and optionally validate them."""
        self.all_endpoints = self.detect_all()

        if validate:
            self.valid_endpoints, self.invalid_endpoints = self.validate_endpoints(self.all_endpoints)
            print(f"Validation: {len(self.valid_endpoints)} valid, {len(self.invalid_endpoints)} invalid endpoints")
            return self.valid_endpoints

        return self.all_endpoints

    def _deduplicate_endpoints(self, endpoints: list[EndpointInfo]) -> list[EndpointInfo]:
        """Remove duplicate endpoints based on method+path+summary.

        For docker-compose and other config-based sources, summary contains
        service name and port info, which must be included in the key to
        preserve all distinct services.
        """
        seen: set[tuple[str, str, str | None]] = set()
        unique: list[EndpointInfo] = []
        for ep in endpoints:
            key = (ep.method.upper(), ep.path, ep.summary)
            if key not in seen:
                seen.add(key)
                unique.append(ep)
        return unique

    def get_endpoints_by_type(self, endpoint_type: str) -> list[EndpointInfo]:
        """Filter endpoints by type."""
        return [ep for ep in self.all_endpoints if ep.endpoint_type == endpoint_type]

    def get_endpoints_by_framework(self, framework: str) -> list[EndpointInfo]:
        """Filter endpoints by framework."""
        return [ep for ep in self.all_endpoints if ep.framework == framework]

    def generate_testql_scenario(self, output_file: Path | None = None, use_validated: bool = False) -> str:
        """Generate TestQL scenario from detected endpoints.

        Args:
            output_file: Optional file to write the scenario to
            use_validated: If True, use only validated endpoints; otherwise use all detected endpoints
        """
        endpoints = self.valid_endpoints if use_validated and self.valid_endpoints else self.all_endpoints

        if not endpoints:
            return ""

        rest_eps = [ep for ep in endpoints if ep.endpoint_type == "rest"]
        graphql_eps = [ep for ep in endpoints if ep.endpoint_type == "graphql"]
        ws_eps = [ep for ep in endpoints if ep.endpoint_type == "websocket"]

        lines = ["# SCENARIO: Auto-detected API Endpoints", "# TYPE: api", ""]
        if use_validated and self.invalid_endpoints:
            lines.append(f"# NOTE: {len(self.invalid_endpoints)} invalid endpoints filtered out during validation")
            lines.append("")

        lines.extend(self._rest_block(rest_eps))
        lines.extend(self._graphql_block(graphql_eps))
        lines.extend(self._ws_block(ws_eps))
        lines += ["ASSERT[1]{field, operator, expected}:", "  status, <, 500"]

        content = "\n".join(lines)
        if output_file:
            output_file.write_text(content)
        return content

    def _rest_block(self, rest_eps: list[EndpointInfo]) -> list[str]:
        """Generate REST API section for scenario."""
        if not rest_eps:
            return []
        lines = [
            "CONFIG[2]{key, value}:",
            "  base_url, ${api_url:-http://localhost:8100}",
            "  timeout_ms, 10000",
            "",
            f"API[{len(rest_eps[:30])}]{{method, endpoint, expected_status}}:",
        ]
        for ep in rest_eps[:30]:
            lines.append(f"  {ep.method}, {ep.path}, {ep._infer_expected_status()}")
        lines.append("")
        return lines

    def _graphql_block(self, graphql_eps: list[EndpointInfo]) -> list[str]:
        """Generate GraphQL section for scenario."""
        if not graphql_eps:
            return []
        lines = [f"GRAPHQL[{len(graphql_eps[:10])}]{{query, variables}}:"]
        for ep in graphql_eps[:10]:
            lines.append(f'  {ep.handler_name or "query"}, {{}}')
        lines.append("")
        return lines

    def _ws_block(self, ws_eps: list[EndpointInfo]) -> list[str]:
        """Generate WebSocket section for scenario."""
        if not ws_eps:
            return []
        lines = [f"WEBSOCKET[{len(ws_eps[:5])}]{{url, action}}:"]
        for ep in ws_eps[:5]:
            lines.append(f"  ws://${{api_url:-localhost:8100}}{ep.path}, connect")
        lines.append("")
        return lines


def detect_endpoints(project_path: str | Path, validate: bool = False, base_url: str = "http://localhost:8100") -> list[EndpointInfo]:
    """Convenience function to detect all endpoints in a project.

    Args:
        project_path: Path to the project
        validate: If True, validate endpoints by attempting to connect
        base_url: Base URL for validation (default: http://localhost:8100)
    """
    detector = UnifiedEndpointDetector(project_path, base_url=base_url)
    if validate:
        return detector.detect_and_validate(validate=True)
    return detector.detect_all()
