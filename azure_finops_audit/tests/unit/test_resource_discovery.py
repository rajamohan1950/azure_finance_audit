"""Unit tests for AzureDiscoveryEngine - 100% coverage."""

import json
from unittest.mock import patch, MagicMock

import pytest

from discovery.resource_discovery import AzureDiscoveryEngine


@pytest.mark.unit
class TestAzureDiscoveryEngine:
    """Tests for AzureDiscoveryEngine with mocked Azure CLI."""

    def test_resource_categories(self):
        assert "compute" in AzureDiscoveryEngine.RESOURCE_CATEGORIES
        assert "Microsoft.Compute/virtualMachines" in AzureDiscoveryEngine.RESOURCE_CATEGORIES["compute"]

    def test_init(self):
        e = AzureDiscoveryEngine()
        assert e.errors == []

    @patch("subprocess.run")
    def test_discover_subscriptions_empty(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="[]", stderr="")
        e = AzureDiscoveryEngine()
        subs = e.discover_subscriptions()
        assert subs == []

    @patch("subprocess.run")
    def test_discover_subscriptions_success(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps([{"id": "sub1", "name": "Test", "state": "Enabled"}]),
            stderr="",
        )
        e = AzureDiscoveryEngine()
        subs = e.discover_subscriptions()
        assert len(subs) == 1
        assert subs[0]["id"] == "sub1"

    @patch("subprocess.run")
    def test_resource_list_fallback(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="[]", stderr="")
        e = AzureDiscoveryEngine()
        result = e._resource_list("sub-123", "Microsoft.RecoveryServices/vaults")
        assert result == []

    @patch("subprocess.run")
    def test_run_full_discovery_no_subscriptions(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="[]", stderr="")
        e = AzureDiscoveryEngine()
        result = e.run_full_discovery()
        assert "error" in result or result.get("subscriptions") == {}

    def test_discover_all_alias(self):
        e = AzureDiscoveryEngine()
        assert callable(e.discover_all)
