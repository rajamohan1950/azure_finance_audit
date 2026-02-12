"""
Integration tests - Pipeline component interactions.
Uses mocked Azure CLI; tests data flow between components.
"""

import pytest
from unittest.mock import patch, MagicMock

from encryption.crypto import SecureVault, SecureLogger
from discovery.resource_discovery import AzureDiscoveryEngine
from discovery.cost_discovery import CostDiscoveryEngine
from discovery.metrics_discovery import MetricsDiscoveryEngine
from analysis.optimizer import OptimizationAnalyzer
from analysis.forecaster import CostForecaster
from analysis.arm_generator import ARMTemplateGenerator
from reports.report_generator import ReportGenerator


@pytest.mark.integration
class TestDiscoveryToOptimizerPipeline:
    """Integration: Discovery → Optimizer data flow."""

    def test_discovery_to_optimizer_flow(self):
        sub_data = {
            "compute": {"app_services": {"plans": [], "apps": []}, "virtual_machines": {"vms": []}},
            "networking": {}, "storage": {}, "databases": {}, "reservations": {},
            "monitoring": {}, "tags": {}, "all_resources": [],
        }
        analyzer = OptimizationAnalyzer()
        opt = analyzer.run_full_analysis({"subscriptions": {"sub1": sub_data}}, {})
        assert "total_recommendations" in opt
        assert "recommendations" in opt


@pytest.mark.integration
class TestDiscoveryToMetricsPipeline:
    """Integration: Discovery → Metrics flattening."""

    def test_flatten_resources_for_metrics(self):
        discovery = {
            "subscriptions": {
                "sub1": {
                    "all_resources": [
                        {"id": "r1", "type": "Microsoft.Web/serverFarms", "name": "p1"},
                    ],
                }
            }
        }
        all_resources = []
        for sub_data in discovery.get("subscriptions", {}).values():
            all_resources.extend(sub_data.get("all_resources", []))
        metrics = MetricsDiscoveryEngine()
        result = metrics.collect_all_metrics(all_resources, max_resources=10)
        assert isinstance(result, dict)


@pytest.mark.integration
class TestEncryptionPipeline:
    """Integration: Encrypt → Save → Decrypt."""

    def test_full_encryption_roundtrip(self, sample_passphrase, tmp_path):
        vault = SecureVault(sample_passphrase)
        data = {"discovery": {"subscriptions": {}}, "costs": {}}
        path = tmp_path / "test.enc"
        vault.encrypt_to_file(data, str(path))
        decrypted = vault.decrypt_from_file(str(path))
        assert decrypted == data
