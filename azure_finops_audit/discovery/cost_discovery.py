"""
Azure FinOps Audit - Cost Discovery & Analysis
===============================================
Pulls actual billing data from Azure Cost Management APIs.
Analyzes trends, anomalies, and waste.
"""

import json
import subprocess
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional


class CostDiscoveryEngine:
    """
    Pulls and analyzes Azure cost data using Cost Management APIs via CLI.
    """

    def __init__(self, logger=None):
        self.logger = logger
        self.errors = []

    def _log(self, level, msg, data=None):
        if self.logger:
            self.logger.log(level, 'cost_discovery', msg, data)
        ts = datetime.now().strftime('%H:%M:%S')
        print(f"  [{ts}] [{level}] {msg}")

    def _az_cli(self, command: str, timeout: int = 180) -> Any:
        """Execute Azure CLI command."""
        try:
            result = subprocess.run(
                f"az {command} --output json",
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            if result.returncode != 0:
                self.errors.append({'command': command[:100], 'error': result.stderr[:300]})
                return None
            if result.stdout.strip():
                return json.loads(result.stdout)
            return None
        except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            self.errors.append({'command': command[:100], 'error': str(e)[:300]})
            return None

    def _az_rest(self, method: str, url: str, body: dict = None, timeout: int = 180) -> Any:
        """Execute Azure REST API call via CLI."""
        cmd = f'rest --method {method} --url "{url}"'
        if body:
            body_str = json.dumps(body).replace('"', '\\"')
            cmd += f' --body "{body_str}"'
        return self._az_cli(cmd, timeout)

    # ── Cost by Service ─────────────────────────────────────────────────

    def get_cost_by_service(self, subscription_id: str, months: int = 3) -> Dict:
        """
        Get cost breakdown by service for the last N months.
        Uses Cost Management query API.
        """
        self._log('INFO', f'Fetching cost by service (last {months} months)...')

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=months * 31)

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/query'
               f'?api-version=2023-11-01')

        body = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.strftime('%Y-%m-%dT00:00:00Z'),
                "to": end_date.strftime('%Y-%m-%dT23:59:59Z')
            },
            "dataset": {
                "granularity": "Monthly",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"},
                    "totalCostUSD": {"name": "CostUSD", "function": "Sum"}
                },
                "grouping": [
                    {"type": "Dimension", "name": "ServiceName"}
                ]
            }
        }

        result = self._az_rest('POST', url, body)
        if result:
            return self._parse_cost_query(result, 'service')

        # Fallback: Use consumption API
        self._log('WARN', 'Cost Management query failed, trying consumption API...')
        return self._get_cost_fallback(subscription_id, start_date, end_date)

    def get_cost_by_resource_group(self, subscription_id: str, months: int = 3) -> Dict:
        """Get cost breakdown by resource group."""
        self._log('INFO', f'Fetching cost by resource group (last {months} months)...')

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=months * 31)

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/query'
               f'?api-version=2023-11-01')

        body = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.strftime('%Y-%m-%dT00:00:00Z'),
                "to": end_date.strftime('%Y-%m-%dT23:59:59Z')
            },
            "dataset": {
                "granularity": "Monthly",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"}
                },
                "grouping": [
                    {"type": "Dimension", "name": "ResourceGroupName"}
                ]
            }
        }

        return self._az_rest('POST', url, body)

    def get_cost_by_resource(self, subscription_id: str, months: int = 3) -> Dict:
        """Get cost breakdown by individual resource (top spenders)."""
        self._log('INFO', f'Fetching cost by resource (last {months} months)...')

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=months * 31)

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/query'
               f'?api-version=2023-11-01')

        body = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.strftime('%Y-%m-%dT00:00:00Z'),
                "to": end_date.strftime('%Y-%m-%dT23:59:59Z')
            },
            "dataset": {
                "granularity": "Monthly",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"}
                },
                "grouping": [
                    {"type": "Dimension", "name": "ResourceId"}
                ]
            }
        }

        return self._az_rest('POST', url, body)

    def get_cost_by_meter(self, subscription_id: str, months: int = 3) -> Dict:
        """Get cost by meter category (detailed billing breakdown)."""
        self._log('INFO', f'Fetching cost by meter category...')

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=months * 31)

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/query'
               f'?api-version=2023-11-01')

        body = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.strftime('%Y-%m-%dT00:00:00Z'),
                "to": end_date.strftime('%Y-%m-%dT23:59:59Z')
            },
            "dataset": {
                "granularity": "Monthly",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"}
                },
                "grouping": [
                    {"type": "Dimension", "name": "MeterCategory"},
                    {"type": "Dimension", "name": "MeterSubCategory"}
                ]
            }
        }

        return self._az_rest('POST', url, body)

    def get_daily_costs(self, subscription_id: str, days: int = 90) -> Dict:
        """Get daily cost trend for anomaly detection."""
        self._log('INFO', f'Fetching daily costs (last {days} days)...')

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/query'
               f'?api-version=2023-11-01')

        body = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.strftime('%Y-%m-%dT00:00:00Z'),
                "to": end_date.strftime('%Y-%m-%dT23:59:59Z')
            },
            "dataset": {
                "granularity": "Daily",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"}
                }
            }
        }

        return self._az_rest('POST', url, body)

    def get_forecast(self, subscription_id: str) -> Dict:
        """Get Azure's native cost forecast."""
        self._log('INFO', 'Fetching cost forecast...')

        start_date = datetime.utcnow()
        end_date = start_date + timedelta(days=90)

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/forecast'
               f'?api-version=2023-11-01')

        body = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.strftime('%Y-%m-%dT00:00:00Z'),
                "to": end_date.strftime('%Y-%m-%dT23:59:59Z')
            },
            "dataset": {
                "granularity": "Monthly",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"}
                }
            }
        }

        return self._az_rest('POST', url, body)

    def get_reservation_recommendations(self, subscription_id: str) -> List[Dict]:
        """Get reservation purchase recommendations."""
        self._log('INFO', 'Fetching reservation recommendations...')

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.CostManagement/'
               f'reservationRecommendations?api-version=2023-11-01'
               f'&$filter=properties/lookBackPeriod eq \'Last30Days\' '
               f'AND properties/scope eq \'Single\'')

        result = self._az_rest('GET', url)
        if result and isinstance(result, dict):
            return result.get('value', [])
        return []

    def get_budgets(self, subscription_id: str) -> List[Dict]:
        """Get existing budgets."""
        self._log('INFO', 'Fetching budgets...')
        budgets = self._az_cli(
            f'consumption budget list --subscription {subscription_id}'
        ) or []
        self._log('INFO', f'Found {len(budgets)} budget(s)')
        return budgets

    # ── Pricing Data ────────────────────────────────────────────────────

    def get_price_sheet(self, subscription_id: str) -> Dict:
        """Get price sheet for the subscription."""
        self._log('INFO', 'Fetching price sheet (this may take a while)...')

        scope = f'/subscriptions/{subscription_id}'
        url = (f'{scope}/providers/Microsoft.Consumption/pricesheets/default'
               f'?api-version=2023-11-01&$top=100')

        return self._az_rest('GET', url)

    # ── Utility Methods ─────────────────────────────────────────────────

    def _parse_cost_query(self, result: Dict, group_name: str) -> Dict:
        """Parse Cost Management query response into structured data."""
        if not result:
            return {}

        columns = result.get('properties', {}).get('columns', [])
        rows = result.get('properties', {}).get('rows', [])

        if not columns or not rows:
            return {'raw': result}

        col_names = [c.get('name', f'col_{i}') for i, c in enumerate(columns)]
        parsed = []
        for row in rows:
            entry = dict(zip(col_names, row))
            parsed.append(entry)

        return {
            'columns': col_names,
            'data': parsed,
            'row_count': len(parsed)
        }

    def _get_cost_fallback(self, subscription_id: str,
                           start_date: datetime, end_date: datetime) -> Dict:
        """Fallback cost retrieval using consumption usage details."""
        self._log('WARN', 'Using fallback consumption API...')
        result = self._az_cli(
            f'consumption usage list --subscription {subscription_id} '
            f'--start-date {start_date.strftime("%Y-%m-%d")} '
            f'--end-date {end_date.strftime("%Y-%m-%d")} '
            f'--top 1000'
        )
        return {'fallback_data': result} if result else {}

    # ── Master Cost Discovery ───────────────────────────────────────────

    def run_full_cost_discovery(self, subscription_id: str) -> Dict:
        """Execute complete cost analysis."""
        self._log('INFO', '=== Starting Cost Discovery ===')

        results = {
            'cost_by_service': self.get_cost_by_service(subscription_id),
            'cost_by_resource_group': self.get_cost_by_resource_group(subscription_id),
            'cost_by_resource': self.get_cost_by_resource(subscription_id),
            'cost_by_meter': self.get_cost_by_meter(subscription_id),
            'daily_costs': self.get_daily_costs(subscription_id),
            'forecast': self.get_forecast(subscription_id),
            'reservation_recommendations': self.get_reservation_recommendations(subscription_id),
            'budgets': self.get_budgets(subscription_id),
            'errors': self.errors,
        }

        self._log('INFO', '=== Cost Discovery Complete ===')
        return results

    def discover_all_costs(self) -> Dict:
        """
        Execute cost discovery across all subscriptions.
        Used by main orchestrator.
        Merges top-level keys for backward compatibility with downstream.
        """
        subs = self._az_cli('account list') or []
        enabled = [s for s in subs if s.get('state') == 'Enabled']
        if not enabled:
            return {'error': 'No enabled subscriptions found', 'errors': self.errors}

        results = {'subscriptions': {}, 'errors': self.errors}
        for sub in enabled:
            sub_id = sub.get('id', '')
            sub_name = sub.get('name', 'Unknown')
            self._log('INFO', f'Cost discovery for subscription: {sub_name}')
            self._az_cli(f'account set --subscription {sub_id}')
            results['subscriptions'][sub_id] = self.run_full_cost_discovery(sub_id)

        # Merge top-level keys for backward compat (forecaster, report, main summary)
        sub_data_list = list(results['subscriptions'].values())
        if sub_data_list:
            first = sub_data_list[0]
            results['cost_by_service'] = first.get('cost_by_service', {})
            results['cost_by_resource_group'] = first.get('cost_by_resource_group', {})
            results['cost_by_resource'] = first.get('cost_by_resource', {})
            results['cost_by_meter'] = first.get('cost_by_meter', {})
            results['daily_costs'] = first.get('daily_costs', {})
            results['forecast'] = first.get('forecast', {})
            results['reservation_recommendations'] = []
            results['budgets'] = []
            for sd in sub_data_list:
                results['reservation_recommendations'].extend(
                    sd.get('reservation_recommendations') or [])
                results['budgets'].extend(sd.get('budgets') or [])

        return results
