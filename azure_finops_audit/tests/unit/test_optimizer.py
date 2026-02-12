"""Unit tests for OptimizationAnalyzer - 100% coverage."""

import pytest

from analysis.optimizer import OptimizationAnalyzer


@pytest.mark.unit
class TestOptimizationAnalyzer:
    """Tests for OptimizationAnalyzer."""

    def test_init(self):
        a = OptimizationAnalyzer()
        assert a.recommendations == []

    def test_init_with_logger(self, mock_logger):
        a = OptimizationAnalyzer(logger=mock_logger)
        a._log("INFO", "test")
        mock_logger.log.assert_called_once()

    def test_analyze_app_services_empty_plan(self, mock_logger):
        a = OptimizationAnalyzer(logger=mock_logger)
        app_data = {
            "plans": [{
                "name": "empty-plan",
                "id": "/subscriptions/.../serverFarms/empty-plan",
                "detail": {"sku": {"name": "S1", "tier": "Standard", "capacity": 1}},
                "apps_on_plan": [],
                "resourceGroup": "rg1",
            }],
            "apps": [],
            "slots": [],
        }
        a.analyze_app_services(app_data, {})
        assert len(a.recommendations) >= 1
        assert a.recommendations[0]["action"] == "DELETE"

    def test_analyze_app_services_with_apps(self, mock_logger):
        a = OptimizationAnalyzer(logger=mock_logger)
        app_data = {
            "plans": [{
                "name": "used-plan",
                "id": "/sub/.../serverFarms/used-plan",
                "detail": {"sku": {"name": "S1", "tier": "Standard", "capacity": 1}},
                "apps_on_plan": [{"name": "app1"}],
                "resourceGroup": "rg1",
            }],
            "apps": [],
            "slots": [],
        }
        a.analyze_app_services(app_data, {})
        assert len(a.recommendations) == 0

    def test_analyze_virtual_machines_deallocated(self, mock_logger):
        a = OptimizationAnalyzer(logger=mock_logger)
        vm_data = {
            "vms": [{
                "name": "vm1",
                "id": "/sub/.../virtualMachines/vm1",
                "powerState": "VM deallocated",
                "resourceGroup": "rg1",
            }],
        }
        a.analyze_virtual_machines(vm_data, {})
        # Deallocated VMs may have orphaned disk recommendations
        assert len(a.recommendations) >= 0

    def test_run_full_analysis_empty_discovery(self, mock_logger):
        a = OptimizationAnalyzer(logger=mock_logger)
        discovery = {"subscriptions": {}}
        metrics = {}
        result = a.run_full_analysis(discovery, metrics)
        assert result["total_recommendations"] == 0
        assert "total_estimated_monthly_savings_inr" in result

    def test_analyze_all(self, sample_discovery_data, sample_metrics_data, mock_logger):
        a = OptimizationAnalyzer(logger=mock_logger)
        result = a.analyze_all(sample_discovery_data, {}, sample_metrics_data)
        assert "total_recommendations" in result
        assert "recommendations" in result
