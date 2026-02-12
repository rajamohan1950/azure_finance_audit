"""Unit tests for main orchestrator - 100% coverage."""

import pytest

from main import AuditOrchestrator


@pytest.mark.unit
class TestAuditOrchestrator:
    """Tests for AuditOrchestrator."""

    def test_init(self, sample_passphrase, temp_output_dir):
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        assert o.passphrase == sample_passphrase
        assert o.output_dir == temp_output_dir
        assert o.results["discovery"] is None

    def test_version(self):
        assert AuditOrchestrator.VERSION == "1.0.0"

    def test_phase_context_manager(self, sample_passphrase, temp_output_dir):
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        with o._phase("test", "Test Phase"):
            pass
        assert "test" in o.audit_state["phases"]
        assert o.audit_state["phases"]["test"]["status"] == "COMPLETED"

    def test_phase_context_manager_exception(self, sample_passphrase, temp_output_dir):
        o = AuditOrchestrator(sample_passphrase, temp_output_dir)
        with o._phase("test", "Test"):
            raise ValueError("test error")
        # Phase suppresses exception (returns True in __exit__) and continues
        assert o.audit_state["phases"]["test"]["status"] == "FAILED"
        assert len(o.audit_state["errors"]) > 0
