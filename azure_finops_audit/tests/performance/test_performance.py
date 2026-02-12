"""
Performance, load, stress, and latency tests.
Uses pytest-benchmark for performance. Load/stress test concurrency.
"""

import pytest
from encryption.crypto import SecureVault, SecureLogger
from analysis.forecaster import CostForecaster
from analysis.optimizer import OptimizationAnalyzer
from reports.report_generator import ReportGenerator


@pytest.mark.performance
class TestEncryptionPerformance:
    """Encryption latency and throughput."""

    def test_encrypt_1kb_latency(self, benchmark, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        data = {"key": "x" * 1000}
        result = benchmark(vault.encrypt_data, data)
        assert len(result) > 100

    def test_decrypt_latency(self, benchmark, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        encrypted = vault.encrypt_data({"x": 1})
        result = benchmark(vault.decrypt_data, encrypted)
        assert result == {"x": 1}


@pytest.mark.performance
class TestForecasterPerformance:
    """Cost forecaster performance."""

    def test_linear_regression_batches(self, benchmark):
        f = CostForecaster()
        x = list(range(1000))
        y = [2 * xi + 1 for xi in x]
        slope, intercept, r2 = benchmark(f._linear_regression, x, y)
        assert abs(slope - 2) < 0.01


@pytest.mark.performance
class TestOptimizerPerformance:
    """Optimizer throughput with large datasets."""

    def test_analyze_many_plans(self, benchmark):
        plans = [{
            "name": f"plan{i}",
            "id": f"/sub/plan{i}",
            "detail": {"sku": {"name": "S1", "tier": "Standard", "capacity": 1}},
            "apps_on_plan": [],
            "resourceGroup": "rg1",
        } for i in range(100)]
        app_data = {"plans": plans, "apps": [], "slots": []}
        analyzer = OptimizationAnalyzer()
        def run():
            analyzer.recommendations = []
            analyzer.analyze_app_services(app_data, {})
        benchmark(run)
        assert len(analyzer.recommendations) == 100


@pytest.mark.load
class TestLoad:
    """Load testing - concurrent operations."""

    def test_concurrent_encryption(self):
        import concurrent.futures
        vault = SecureVault("load_test_pass")
        def enc_dec():
            return vault.decrypt_data(vault.encrypt_data({"i": 1}))
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(lambda _: enc_dec(), range(50)))
        assert all(r == {"i": 1} for r in results)


@pytest.mark.stress
class TestStress:
    """Stress testing - resource limits."""

    def test_large_payload_encryption(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        data = {"payload": "x" * (1024 * 1024)}  # 1MB
        enc = vault.encrypt_data(data)
        dec = vault.decrypt_data(enc)
        assert dec == data
