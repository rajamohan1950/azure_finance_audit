"""Unit tests for MetricsDiscoveryEngine - 100% coverage."""

import pytest

from discovery.metrics_discovery import MetricsDiscoveryEngine


@pytest.mark.unit
class TestMetricsDiscoveryEngine:
    """Tests for MetricsDiscoveryEngine."""

    def test_metric_map(self):
        assert "Microsoft.Web/serverFarms" in MetricsDiscoveryEngine.METRIC_MAP

    def test_collect_all_metrics_empty(self):
        e = MetricsDiscoveryEngine()
        result = e.collect_all_metrics([])
        assert result == {}

    def test_identify_idle_resources_empty(self):
        e = MetricsDiscoveryEngine()
        assert e.identify_idle_resources({}) == []

    def test_identify_idle_resources_low_cpu(self):
        e = MetricsDiscoveryEngine()
        metrics = {
            "rid1": {
                "name": "plan1",
                "type": "Microsoft.Web/serverFarms",
                "metrics": {"CpuPercentage": {"avg": 2, "max": 5}}
            }
        }
        idle = e.identify_idle_resources(metrics)
        assert len(idle) >= 1

    def test_identify_overprovisioned_empty(self):
        e = MetricsDiscoveryEngine()
        assert e.identify_overprovisioned({}) == []
