"""Unit tests for CostForecaster - 100% coverage."""

import pytest

from analysis.forecaster import CostForecaster


@pytest.mark.unit
class TestCostForecaster:
    """Tests for CostForecaster."""

    def test_linear_regression_basic(self):
        f = CostForecaster()
        x, y = [1, 2, 3, 4, 5], [2, 4, 6, 8, 10]
        slope, intercept, r2 = f._linear_regression(x, y)
        assert abs(slope - 2) < 0.01
        assert abs(intercept) < 0.01
        assert r2 > 0.99

    def test_linear_regression_single_point(self):
        f = CostForecaster()
        slope, intercept, r2 = f._linear_regression([1], [5])
        assert slope == 0
        assert intercept == 5
        assert r2 == 0

    def test_linear_regression_empty(self):
        f = CostForecaster()
        slope, intercept, r2 = f._linear_regression([], [])
        assert slope == 0
        assert intercept == 0
        assert r2 == 0

    def test_forecast_costs_insufficient_data(self, sample_cost_data):
        f = CostForecaster()
        # Minimal cost data with no monthly aggregation
        result = f.forecast_costs({"cost_by_service": {}}, months_ahead=6)
        assert "error" in result or "data_points" in result

    def test_forecast_costs_with_data(self):
        f = CostForecaster()
        cost_data = {
            "daily_costs": {
                "properties": {"rows": [
                    [100, "2024-01-01"], [110, "2024-01-02"], [105, "2024-01-03"],
                    [120, "2024-02-01"], [115, "2024-02-02"],
                    [130, "2024-03-01"], [125, "2024-03-02"],
                ]}
            }
        }
        result = f.forecast_costs(cost_data, months_ahead=3)
        assert "forecast" in result
        assert "historical" in result
        assert len(result["forecast"]) == 3

    def test_forecast_with_optimizations(self, sample_cost_data, sample_optimization_data):
        f = CostForecaster()
        sample_cost_data["daily_costs"] = {
            "properties": {"rows": [
                [1000, "2024-01-01"], [1100, "2024-02-01"], [1200, "2024-03-01"],
            ]}
        }
        result = f.forecast_with_optimizations(
            cost_data=sample_cost_data,
            optimization_results=sample_optimization_data,
            months_ahead=6,
        )
        assert "baseline_forecast" in result
        assert "optimized_forecast" in result
        assert "savings_summary" in result
        assert "implementation_phases" in result

    def test_generate_executive_summary(self, sample_optimization_data):
        f = CostForecaster()
        forecast_data = {
            "baseline_forecast": {"summary": {"current_monthly": 10000}, "trend": {"direction": "INCREASING"}},
            "optimized_forecast": [],
            "savings_summary": {"total_monthly_savings_potential": 5000, "quick_wins_monthly": 1000},
            "implementation_phases": [],
        }
        summary = f.generate_executive_summary(forecast_data, sample_optimization_data)
        assert "headline" in summary
        assert "current_state" in summary
        assert "optimized_state" in summary
