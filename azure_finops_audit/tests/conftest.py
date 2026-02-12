"""
Pytest fixtures and configuration for Azure FinOps Audit tests.
Shared fixtures, mocks, and test data.
"""

import json
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture
def sample_passphrase():
    """Test passphrase for encryption (never use in production)."""
    return "test_passphrase_do_not_use"


@pytest.fixture
def temp_output_dir(tmp_path):
    """Temporary output directory for audit results."""
    out = tmp_path / "audit_output"
    out.mkdir()
    return str(out)


@pytest.fixture
def mock_logger():
    """Mock SecureLogger that captures log entries."""
    logger = MagicMock()
    logger.log = MagicMock()
    return logger


@pytest.fixture
def sample_subscription():
    """Sample Azure subscription dict."""
    return {
        "id": "sub-12345-67890",
        "name": "Test Subscription",
        "state": "Enabled",
    }


@pytest.fixture
def sample_discovery_data():
    """Minimal discovery data structure for testing."""
    return {
        "meta": {"subscription_count": 1},
        "subscriptions": {
            "sub-123": {
                "info": {"name": "Test Sub", "id": "sub-123", "state": "Enabled"},
                "all_resources": [
                    {"id": "/subscriptions/sub-123/resourceGroups/rg1/providers/Microsoft.Web/serverFarms/plan1",
                     "type": "Microsoft.Web/serverFarms", "name": "plan1"},
                    {"id": "/subscriptions/sub-123/resourceGroups/rg1/providers/Microsoft.Compute/virtualMachines/vm1",
                     "type": "Microsoft.Compute/virtualMachines", "name": "vm1"},
                ],
                "compute": {
                    "app_services": {"plans": [], "apps": [], "slots": []},
                    "virtual_machines": {"vms": [], "scale_sets": []},
                },
                "networking": {},
                "storage": {},
                "databases": {},
            }
        }
    }


@pytest.fixture
def sample_cost_data():
    """Sample cost data for testing."""
    return {
        "cost_by_service": {
            "properties": {"rows": [
                [1000.0, "Virtual Machines"],
                [500.0, "Storage"],
            ]}
        },
        "daily_costs": {"properties": {"rows": [
            [100.0, "2024-01-01"],
            [110.0, "2024-01-02"],
        ]}},
        "budgets": [],
        "reservation_recommendations": [],
    }


@pytest.fixture
def sample_metrics_data():
    """Sample metrics data for testing."""
    return {
        "rid1": {
            "name": "plan1",
            "type": "Microsoft.Web/serverFarms",
            "metrics": {"CpuPercentage": {"avg": 10, "max": 30}}
        }
    }


@pytest.fixture
def sample_optimization_data():
    """Sample optimization results."""
    return {
        "total_recommendations": 2,
        "total_estimated_monthly_savings_inr": 5000,
        "recommendations": [
            {"id": "OPT-0001", "priority": 1, "action": "DELETE",
             "estimated_monthly_savings_inr": 3000, "resource_name": "plan1", "effort": "LOW"},
            {"id": "OPT-0002", "priority": 2, "action": "DOWNSIZE",
             "estimated_monthly_savings_inr": 2000, "resource_name": "vm1", "effort": "MEDIUM"},
        ]
    }


@pytest.fixture
def mock_az_cli_ok(monkeypatch):
    """Mock Azure CLI to return success with empty data."""
    def fake_run(cmd, *args, **kwargs):
        class Result:
            returncode = 0
            stdout = "[]"
            stderr = ""
        return Result()
    monkeypatch.setattr("subprocess.run", fake_run)
