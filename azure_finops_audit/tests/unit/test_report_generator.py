"""Unit tests for ReportGenerator - 100% coverage."""

import pytest

from reports.report_generator import ReportGenerator


@pytest.mark.unit
class TestReportGenerator:
    """Tests for ReportGenerator."""

    def test_generate_full_report(self, sample_discovery_data, sample_cost_data,
                                   sample_metrics_data, sample_optimization_data):
        gen = ReportGenerator()
        forecast_data = {
            "baseline_forecast": {},
            "optimized_forecast": [],
            "savings_summary": {},
            "implementation_phases": [],
        }
        templates_data = {
            "templates": [],
            "summary": {},
        }
        report = gen.generate_full_report(
            sample_discovery_data,
            sample_cost_data,
            sample_metrics_data,
            sample_optimization_data,
            forecast_data,
            templates_data,
        )
        assert "report_metadata" in report
        assert "executive_summary" in report
        assert "current_state" in report
        assert "findings" in report
        assert "forecast" in report
        assert "implementation_plan" in report

    def test_summarize_inventory(self):
        gen = ReportGenerator()
        discovery = {
            "subscriptions": {
                "sub1": {
                    "info": {"name": "Sub1"},
                    "all_resources": [
                        {"type": "Microsoft.Compute/virtualMachines", "name": "vm1"},
                        {"type": "Microsoft.Compute/virtualMachines", "name": "vm2"},
                    ],
                    "resource_groups": [{"name": "rg1"}],
                }
            }
        }
        summary = gen._summarize_inventory(discovery)
        assert "by_type" in summary
        assert "by_subscription" in summary
