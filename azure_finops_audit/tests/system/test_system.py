"""
System tests - validate system behavior and constraints.
"""

import pytest
import sys
from pathlib import Path

# Add project root
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


@pytest.mark.system
class TestSystemRequirements:
    """System dependency and environment checks."""

    def test_python_version(self):
        assert sys.version_info >= (3, 8)

    def test_cryptography_import(self):
        import cryptography
        assert cryptography

    def test_main_module_import(self):
        import main
        assert hasattr(main, "AuditOrchestrator")

    def test_all_modules_importable(self):
        from encryption.crypto import SecureVault
        from discovery.resource_discovery import AzureDiscoveryEngine
        from discovery.cost_discovery import CostDiscoveryEngine
        from discovery.metrics_discovery import MetricsDiscoveryEngine
        from analysis.optimizer import OptimizationAnalyzer
        from analysis.forecaster import CostForecaster
        from analysis.arm_generator import ARMTemplateGenerator
        from reports.report_generator import ReportGenerator
        assert True


@pytest.mark.system
class TestUptimeChecks:
    """Checks that simulate uptime/reliability."""

    def test_orchestrator_initialization_repeatability(self, sample_passphrase, temp_output_dir):
        from main import AuditOrchestrator
        for _ in range(5):
            o = AuditOrchestrator(sample_passphrase, temp_output_dir)
            assert o.vault is None
            assert o.results["discovery"] is None

    def test_encryption_vault_repeatability(self, sample_passphrase):
        from encryption.crypto import SecureVault
        vault1 = SecureVault(sample_passphrase)
        vault2 = SecureVault(sample_passphrase)
        data = {"test": 1}
        enc1 = vault1.encrypt_data(data)
        dec2 = vault2.decrypt_data(enc1)
        assert dec2 == data  # Same passphrase can decrypt
