"""
Token-based Azure discovery - uses REST API with Bearer token.
No az CLI. Runs in backend with user's OAuth token.
"""

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

BASE = "https://management.azure.com"


def _req(
    method: str,
    path: str,
    token: str,
    body: Optional[Dict] = None,
    params: Optional[Dict] = None,
    timeout: float = 120,
) -> Optional[Any]:
    url = f"{BASE}{path}" if path.startswith("/") else f"{BASE}/{path}"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    try:
        r = httpx.request(method, url, headers=headers, json=body, params=params, timeout=timeout)
        if r.status_code >= 400:
            return None
        if r.content:
            return r.json()
        return {}
    except Exception:
        return None


def discover_subscriptions(token: str) -> List[Dict]:
    """List subscriptions accessible with this token."""
    data = _req("GET", "/subscriptions?api-version=2020-01-01", token)
    if data and "value" in data:
        return [s for s in data["value"] if s.get("state") == "Enabled"]
    return []


def discover_resources(token: str, subscription_id: str) -> List[Dict]:
    """List all resources in subscription."""
    data = _req(
        "GET",
        f"/subscriptions/{subscription_id}/resources?api-version=2021-04-01",
        token,
    )
    if data and "value" in data:
        return data["value"]
    return []


def discover_resource_groups(token: str, subscription_id: str) -> List[Dict]:
    """List resource groups."""
    data = _req(
        "GET",
        f"/subscriptions/{subscription_id}/resourcegroups?api-version=2021-04-01",
        token,
    )
    if data and "value" in data:
        return data["value"]
    return []


def get_cost_by_service(token: str, subscription_id: str, months: int = 3) -> Dict:
    """Cost by service via Cost Management API."""
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=months * 31)
    scope = f"/subscriptions/{subscription_id}"
    body = {
        "type": "ActualCost",
        "timeframe": "Custom",
        "timePeriod": {
            "from": start_date.strftime("%Y-%m-%dT00:00:00Z"),
            "to": end_date.strftime("%Y-%m-%dT23:59:59Z"),
        },
        "dataset": {
            "granularity": "Monthly",
            "aggregation": {"totalCost": {"name": "Cost", "function": "Sum"}},
            "grouping": [{"type": "Dimension", "name": "ServiceName"}],
        },
    }
    return _req(
        "POST",
        f"{scope}/providers/Microsoft.CostManagement/query?api-version=2023-11-01",
        token,
        body=body,
    ) or {}


def run_full_discovery(token: str) -> Dict:
    """
    Run full discovery with token. Returns same structure as az CLI version.
    """
    subs = discover_subscriptions(token)
    if not subs:
        return {"error": "No subscriptions found", "subscriptions": {}}

    result = {
        "meta": {
            "discovery_started": datetime.utcnow().isoformat(),
            "subscription_count": len(subs),
            "method": "token",
        },
        "subscriptions": {},
    }

    for sub in subs:
        sub_id = sub.get("id", "")
        sub_name = sub.get("name", "Unknown")
        if sub.get("state") != "Enabled":
            continue

        rgs = discover_resource_groups(token, sub_id)
        resources = discover_resources(token, sub_id)

        # Group resources by type for compatibility
        by_type = {}
        for r in resources:
            t = r.get("type", "Unknown")
            if t not in by_type:
                by_type[t] = []
            by_type[t].append(r)

        result["subscriptions"][sub_id] = {
            "info": sub,
            "resource_groups": rgs,
            "all_resources": resources,
            "compute": {
                "app_services": {"plans": [], "apps": []},
                "virtual_machines": {"vms": [], "scale_sets": []},
                "aks_clusters": [],
                "container_apps": [],
                "functions": [],
            },
            "networking": {"vnets": [], "load_balancers": [], "public_ips": []},
            "storage": {"accounts": [], "managed_disks": []},
            "databases": {"sql_servers": [], "redis": [], "cosmosdb": [], "mysql": [], "postgresql": []},
            "monitoring": {"log_analytics": [], "app_insights": []},
            "security": {"key_vaults": [], "managed_identities": []},
            "backup": {"backup_vaults": []},
            "automation": {"automation_accounts": []},
            "reservations": {"reservations": []},
            "tags": {},
        }

        # Populate from all_resources
        for r in resources:
            t = r.get("type", "")
            if "Microsoft.Web/serverFarms" in t or "Microsoft.Web/sites" in t:
                if "serverFarms" in t:
                    result["subscriptions"][sub_id]["compute"]["app_services"]["plans"].append(r)
                else:
                    result["subscriptions"][sub_id]["compute"]["app_services"]["apps"].append(r)
            elif "Microsoft.Compute/virtualMachines" in t:
                result["subscriptions"][sub_id]["compute"]["virtual_machines"]["vms"].append(r)
            elif "Microsoft.ContainerService/managedClusters" in t:
                result["subscriptions"][sub_id]["compute"]["aks_clusters"].append(r)
            elif "Microsoft.App/containerApps" in t:
                result["subscriptions"][sub_id]["compute"]["container_apps"].append(r)
            elif "Microsoft.Network/virtualNetworks" in t:
                result["subscriptions"][sub_id]["networking"]["vnets"].append(r)
            elif "Microsoft.Network/loadBalancers" in t:
                result["subscriptions"][sub_id]["networking"]["load_balancers"].append(r)
            elif "Microsoft.Network/publicIPAddresses" in t:
                result["subscriptions"][sub_id]["networking"]["public_ips"].append(r)
            elif "Microsoft.Storage/storageAccounts" in t:
                result["subscriptions"][sub_id]["storage"]["accounts"].append(r)
            elif "Microsoft.Cache/Redis" in t:
                result["subscriptions"][sub_id]["databases"]["redis"].append(r)
            elif "Microsoft.DocumentDB" in t:
                result["subscriptions"][sub_id]["databases"]["cosmosdb"].append(r)
            elif "Microsoft.KeyVault" in t:
                result["subscriptions"][sub_id]["security"]["key_vaults"].append(r)
            elif "Microsoft.RecoveryServices" in t:
                result["subscriptions"][sub_id]["backup"]["backup_vaults"].append(r)
            elif "Microsoft.Automation" in t:
                result["subscriptions"][sub_id]["automation"]["automation_accounts"].append(r)

    result["meta"]["discovery_completed"] = datetime.utcnow().isoformat()
    return result
