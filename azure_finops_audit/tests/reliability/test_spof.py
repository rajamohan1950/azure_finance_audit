"""
Single Point of Failure (SPOF) analysis and reliability tests.
Identifies critical failure points and validates recovery paths.
"""

import pytest
from unittest.mock import patch, MagicMock

from encryption.crypto import SecureVault, SecureLogger
from discovery.resource_discovery import AzureDiscoveryEngine
from discovery.cost_discovery import CostDiscoveryEngine
from discovery.metrics_discovery import MetricsDiscoveryEngine
from analysis.optimizer import OptimizationAnalyzer
from analysis.forecaster import CostForecaster
from main import AuditOrchestrator


@pytest.mark.regression
class TestSPOFEncryption:
    """SPOF: Encryption module failures."""

    def test_wrong_passphrase_does_not_raise_generic(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        enc = vault.encrypt_data({"x": 1})
        other = SecureVault("wrong")
        with pytest.raises(Exception):
            other.decrypt_data(enc)

    def test_corrupt_ciphertext_raises(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        enc = vault.encrypt_data({"x": 1})
        corrupt = bytearray(enc)
        corrupt[-1] ^= 0xFF
        with pytest.raises(Exception):
            vault.decrypt_data(bytes(corrupt))


@pytest.mark.regression
class TestSPOFDiscovery:
    """SPOF: Discovery failures (Azure CLI, network)."""

    @patch("subprocess.run")
    def test_az_cli_failure_returns_none(self, mock_run):
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="Error")
        e = AzureDiscoveryEngine()
        result = e._az_cli("account list")
        assert result is None
        assert len(e.errors) > 0

    @patch("subprocess.run")
    def test_az_cli_timeout_handled(self, mock_run):
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired("az", 60)
        e = AzureDiscoveryEngine()
        result = e._az_cli("account list")
        assert result is None


@pytest.mark.regression
class TestSPOFOrchestrator:
    """SPOF: Orchestrator phase failures."""

    def test_phase_suppresses_exception_continues(self, sample_passphrase, temp_output_dir):
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        with o._phase("test", "Test"):
            raise ValueError("simulated failure")
        assert o.audit_state["phases"]["test"]["status"] == "FAILED"
        assert len(o.audit_state["errors"]) > 0


@pytest.mark.regression
class TestReliability:
    """Reliability - repeated execution stability."""

    def test_optimizer_empty_inputs(self):
        a = OptimizationAnalyzer()
        result = a.run_full_analysis({}, {})
        assert "total_recommendations" in result
        assert result["total_recommendations"] == 0

    def test_forecaster_insufficient_data(self):
        f = CostForecaster()
        result = f.forecast_costs({}, 6)
        assert "error" in result or "data_points" in result
