"""
Functional tests - End-to-end audit flow.
Uses mocked Azure CLI; validates full pipeline execution.
"""

import pytest
from unittest.mock import patch, MagicMock

from main import AuditOrchestrator
from encryption.crypto import SecureVault


@pytest.mark.functional
class TestEndToEndAudit:
    """Full pipeline execution tests."""

    @patch("subprocess.run")
    def test_initialize_succeeds(self, mock_run, sample_passphrase, temp_output_dir):
        mock_run.return_value = MagicMock(returncode=0, stdout='{"name":"test"}', stderr="")
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        assert o.initialize() is True

    @patch("subprocess.run")
    def test_initialize_fails_no_az(self, mock_run, sample_passphrase, temp_output_dir):
        mock_run.side_effect = FileNotFoundError("az not found")
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        assert o.initialize() is False

    @pytest.mark.timeout(30)
    @patch("subprocess.run")
    def test_full_audit_flow_mocked(self, mock_run, sample_passphrase, temp_output_dir):
        mock_run.return_value = MagicMock(returncode=0, stdout='{"name":"test"}', stderr="")
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        assert o.initialize() is True
        mock_discovery = {
            "meta": {},
            "subscriptions": {"sub1": {
                "all_resources": [],
                "compute": {"app_services": {"plans": [], "apps": []}, "virtual_machines": {"vms": []}},
                "networking": {}, "storage": {}, "databases": {}, "monitoring": {},
                "security": {}, "integration": {}, "reservations": {}, "tags": {},
                "backup": {}, "automation": {}, "communication": {}, "defender": {},
                "arc": {}, "foundry_tools": {}, "resource_groups": []
            }}
        }
        with patch("main.AzureDiscoveryEngine") as MockEngine:
            MockEngine.return_value.discover_all.return_value = mock_discovery
            o.run_discovery()
        assert o.results["discovery"] == mock_discovery
        with patch("main.CostDiscoveryEngine") as MockCost:
            MockCost.return_value.discover_all_costs.return_value = {
                "cost_by_service": {}, "subscriptions": {}, "budgets": [],
                "reservation_recommendations": [], "daily_costs": {}, "forecast": {},
                "cost_by_resource_group": {}, "cost_by_resource": {}, "cost_by_meter": {},
            }
            o.run_cost_analysis()
        # Metrics uses subprocess for az monitor - patch to return empty
        with patch("discovery.metrics_discovery.subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="{}", stderr="")
            o.run_metrics_collection()
        o.run_optimization_analysis()
        o.run_forecasting()
        o.run_arm_generation()
        o.run_report_generation()
        assert o.results["report"] is not None
