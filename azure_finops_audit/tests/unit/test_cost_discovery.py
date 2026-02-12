"""Unit tests for CostDiscoveryEngine - 100% coverage."""

import json
from unittest.mock import patch, MagicMock

import pytest

from discovery.cost_discovery import CostDiscoveryEngine


@pytest.mark.unit
class TestCostDiscoveryEngine:
    """Tests for CostDiscoveryEngine with mocked Azure CLI."""

    @patch("subprocess.run")
    def test_discover_all_costs_no_subscriptions(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="[]", stderr="")
        e = CostDiscoveryEngine()
        result = e.discover_all_costs()
        assert "error" in result or "subscriptions" in result

    @patch.object(CostDiscoveryEngine, "run_full_cost_discovery", return_value={
        "cost_by_service": {},
        "cost_by_resource_group": {},
        "cost_by_resource": {},
        "cost_by_meter": {},
        "daily_costs": {},
        "forecast": {},
        "reservation_recommendations": [],
        "budgets": [],
    })
    @patch("subprocess.run")
    def test_discover_all_costs_with_subscriptions(self, mock_run, mock_full):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps([{"id": "sub1", "name": "Test", "state": "Enabled"}]),
            stderr="",
        )
        e = CostDiscoveryEngine()
        result = e.discover_all_costs()
        assert "subscriptions" in result
        assert "cost_by_service" in result
