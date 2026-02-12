"""
Regression test suite - critical paths that must not break.
Run on every commit/change. Fast execution.
"""

import pytest
from encryption.crypto import SecureVault, SecureLogger
from analysis.optimizer import OptimizationAnalyzer
from analysis.forecaster import CostForecaster
from analysis.arm_generator import ARMTemplateGenerator
from reports.report_generator import ReportGenerator


@pytest.mark.regression
class TestRegressionCriticalPaths:
    """Critical paths - must pass on every change."""

    def test_encryption_roundtrip(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        data = {"discovery": {"subscriptions": {}}, "costs": {}}
        assert vault.decrypt_data(vault.encrypt_data(data)) == data

    def test_optimizer_empty_input(self):
        a = OptimizationAnalyzer()
        r = a.run_full_analysis({"subscriptions": {}}, {})
        assert r["total_recommendations"] == 0
        assert "total_estimated_monthly_savings_inr" in r

    def test_forecaster_linear_regression(self):
        f = CostForecaster()
        slope, intercept, r2 = f._linear_regression([1, 2, 3], [2, 4, 6])
        assert abs(slope - 2) < 0.01
        assert r2 > 0.99

    def test_arm_generator_base_template(self):
        g = ARMTemplateGenerator()
        t = g._base_template("test")
        assert t["$schema"]
        assert "resources" in t

    def test_report_generator_full_report(self, sample_discovery_data, sample_cost_data,
                                          sample_metrics_data, sample_optimization_data):
        gen = ReportGenerator()
        forecast = {"baseline_forecast": {}, "optimized_forecast": [],
                    "savings_summary": {}, "implementation_phases": []}
        templates = {"templates": [], "summary": {}}
        report = gen.generate_full_report(
            sample_discovery_data, sample_cost_data, sample_metrics_data,
            sample_optimization_data, forecast, templates)
        assert "report_metadata" in report
        assert "findings" in report
