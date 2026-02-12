"""
Azure FinOps Audit - Metrics & Utilization Discovery
=====================================================
Pulls actual performance metrics from Azure Monitor.
Identifies underutilized resources based on real data.
"""

import json
import subprocess
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional


class MetricsDiscoveryEngine:
    """
    Collects performance metrics for all billable resources.
    Used to identify over-provisioned and idle resources.
    """

    # Metric definitions by resource type
    METRIC_MAP = {
        'Microsoft.Web/serverFarms': {
            'metrics': ['CpuPercentage', 'MemoryPercentage', 'DiskQueueLength'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.Web/sites': {
            'metrics': ['CpuTime', 'Requests', 'Http5xx', 'AverageResponseTime',
                       'BytesReceived', 'BytesSent'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.Compute/virtualMachines': {
            'metrics': ['Percentage CPU', 'Available Memory Bytes',
                       'Network In Total', 'Network Out Total',
                       'Disk Read Bytes', 'Disk Write Bytes'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.Sql/servers/databases': {
            'metrics': ['cpu_percent', 'dtu_consumption_percent', 'storage_percent',
                       'connection_successful', 'deadlock'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.DocumentDB/databaseAccounts': {
            'metrics': ['TotalRequestUnits', 'TotalRequests',
                       'NormalizedRUConsumption', 'DataUsage'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.Cache/Redis': {
            'metrics': ['percentProcessorTime', 'usedmemorypercentage',
                       'connectedclients', 'totalcommandsprocessed',
                       'cachehits', 'cachemisses'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.ContainerService/managedClusters': {
            'metrics': ['node_cpu_usage_percentage', 'node_memory_rss_percentage',
                       'kube_pod_status_ready'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.Network/applicationGateways': {
            'metrics': ['TotalRequests', 'CurrentConnections',
                       'HealthyHostCount', 'UnhealthyHostCount',
                       'Throughput', 'FailedRequests'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.Network/loadBalancers': {
            'metrics': ['ByteCount', 'PacketCount', 'SYNCount'],
            'timespan': 'P7D',
            'interval': 'PT1H',
        },
        'Microsoft.Network/publicIPAddresses': {
            'metrics': ['ByteCount', 'PacketCount'],
            'timespan': 'P7D',
            'interval': 'PT1H',
        },
        'Microsoft.Storage/storageAccounts': {
            'metrics': ['UsedCapacity', 'Transactions', 'Ingress', 'Egress'],
            'timespan': 'P30D',
            'interval': 'P1D',
        },
        'Microsoft.EventHub/namespaces': {
            'metrics': ['IncomingMessages', 'OutgoingMessages',
                       'ThrottledRequests', 'ActiveConnections'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
        'Microsoft.ServiceBus/namespaces': {
            'metrics': ['IncomingMessages', 'OutgoingMessages',
                       'ActiveConnections', 'ThrottledRequests'],
            'timespan': 'P30D',
            'interval': 'PT1H',
        },
    }

    def __init__(self, logger=None):
        self.logger = logger
        self.errors = []

    def _log(self, level, msg, data=None):
        if self.logger:
            self.logger.log(level, 'metrics', msg, data)
        ts = datetime.now().strftime('%H:%M:%S')
        print(f"  [{ts}] [{level}] {msg}")

    def _az_cli(self, command: str, timeout: int = 60) -> Any:
        """Execute Azure CLI command."""
        try:
            result = subprocess.run(
                f"az {command} --output json",
                shell=True, capture_output=True, text=True, timeout=timeout
            )
            if result.returncode != 0:
                self.errors.append({'command': command[:80], 'error': result.stderr[:200]})
                return None
            return json.loads(result.stdout) if result.stdout.strip() else None
        except Exception as e:
            self.errors.append({'command': command[:80], 'error': str(e)[:200]})
            return None

    def get_resource_metrics(self, resource_id: str, resource_type: str) -> Dict:
        """Get metrics for a specific resource."""
        metric_config = self.METRIC_MAP.get(resource_type)
        if not metric_config:
            return {'note': f'No metrics configured for {resource_type}'}

        metrics_str = ' '.join(metric_config['metrics'])
        timespan = metric_config['timespan']
        interval = metric_config['interval']

        result = self._az_cli(
            f'monitor metrics list --resource "{resource_id}" '
            f'--metric {metrics_str} '
            f'--interval {interval} '
            f'--start-time {(datetime.utcnow() - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")} '
            f'--end-time {datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")} '
            f'--aggregation Average Maximum Minimum',
            timeout=90
        )

        if not result:
            return {'error': 'Failed to fetch metrics'}

        return self._summarize_metrics(result)

    def _summarize_metrics(self, raw_metrics: Any) -> Dict:
        """Summarize raw metrics into actionable stats."""
        if not raw_metrics:
            return {}

        summary = {}
        metrics_list = raw_metrics if isinstance(raw_metrics, list) else raw_metrics.get('value', [])

        for metric in metrics_list:
            name = metric.get('name', {}).get('value', 'unknown')
            timeseries = metric.get('timeseries', [])

            values = []
            for ts in timeseries:
                for dp in ts.get('data', []):
                    avg = dp.get('average')
                    if avg is not None:
                        values.append(avg)

            if values:
                summary[name] = {
                    'avg': round(sum(values) / len(values), 2),
                    'max': round(max(values), 2),
                    'min': round(min(values), 2),
                    'p95': round(sorted(values)[int(len(values) * 0.95)], 2) if len(values) > 20 else round(max(values), 2),
                    'samples': len(values),
                    'zero_count': sum(1 for v in values if v == 0),
                    'zero_pct': round(sum(1 for v in values if v == 0) / len(values) * 100, 1),
                }

        return summary

    def collect_all_metrics(self, resources: List[Dict], max_resources: int = 200) -> Dict:
        """
        Collect metrics for all billable resources.
        Prioritizes high-cost resource types.
        """
        self._log('INFO', f'Collecting metrics for up to {max_resources} resources...')

        # Priority order for metric collection
        priority_types = [
            'Microsoft.Web/serverFarms',
            'Microsoft.Compute/virtualMachines',
            'Microsoft.Sql/servers/databases',
            'Microsoft.DocumentDB/databaseAccounts',
            'Microsoft.Cache/Redis',
            'Microsoft.ContainerService/managedClusters',
            'Microsoft.Network/applicationGateways',
            'Microsoft.Web/sites',
            'Microsoft.Storage/storageAccounts',
            'Microsoft.Network/loadBalancers',
            'Microsoft.EventHub/namespaces',
            'Microsoft.ServiceBus/namespaces',
        ]

        # Sort resources by priority
        def priority_sort(r):
            rtype = r.get('type', '')
            try:
                return priority_types.index(rtype)
            except ValueError:
                return 999

        sorted_resources = sorted(resources, key=priority_sort)

        metrics_results = {}
        collected = 0

        for resource in sorted_resources:
            if collected >= max_resources:
                break

            resource_id = resource.get('id', '')
            resource_type = resource.get('type', '')
            resource_name = resource.get('name', '')

            if resource_type not in self.METRIC_MAP:
                continue

            self._log('INFO', f'Metrics: {resource_name} ({resource_type.split("/")[-1]})')
            metrics = self.get_resource_metrics(resource_id, resource_type)

            if metrics and 'error' not in metrics:
                metrics_results[resource_id] = {
                    'name': resource_name,
                    'type': resource_type,
                    'metrics': metrics
                }
                collected += 1

        self._log('INFO', f'Collected metrics for {collected} resources')
        return metrics_results

    def identify_idle_resources(self, metrics_data: Dict) -> List[Dict]:
        """Identify resources with near-zero utilization."""
        idle = []

        for resource_id, data in metrics_data.items():
            metrics = data.get('metrics', {})
            name = data.get('name', '')
            rtype = data.get('type', '')

            is_idle = False
            reason = []

            # App Service Plans: CPU < 5% avg
            if rtype == 'Microsoft.Web/serverFarms':
                cpu = metrics.get('CpuPercentage', {})
                mem = metrics.get('MemoryPercentage', {})
                if cpu.get('avg', 100) < 5:
                    is_idle = True
                    reason.append(f"CPU avg {cpu.get('avg')}%")
                if mem.get('avg', 100) < 10:
                    reason.append(f"Memory avg {mem.get('avg')}%")

            # VMs: CPU < 5% avg
            elif rtype == 'Microsoft.Compute/virtualMachines':
                cpu = metrics.get('Percentage CPU', {})
                if cpu.get('avg', 100) < 5:
                    is_idle = True
                    reason.append(f"CPU avg {cpu.get('avg')}%")

            # SQL DBs: DTU < 5% avg
            elif 'Sql' in rtype:
                dtu = metrics.get('dtu_consumption_percent', {})
                cpu = metrics.get('cpu_percent', {})
                if dtu.get('avg', 100) < 5 or cpu.get('avg', 100) < 5:
                    is_idle = True
                    reason.append(f"DTU avg {dtu.get('avg', 'N/A')}%, CPU avg {cpu.get('avg', 'N/A')}%")

            # Redis: CPU < 5%
            elif rtype == 'Microsoft.Cache/Redis':
                cpu = metrics.get('percentProcessorTime', {})
                if cpu.get('avg', 100) < 5:
                    is_idle = True
                    reason.append(f"CPU avg {cpu.get('avg')}%")

            # Web Apps: 0 requests
            elif rtype == 'Microsoft.Web/sites':
                reqs = metrics.get('Requests', {})
                if reqs.get('avg', 1) == 0 or reqs.get('zero_pct', 0) > 95:
                    is_idle = True
                    reason.append(f"Zero traffic ({reqs.get('zero_pct', 0)}% zero)")

            if is_idle:
                idle.append({
                    'resource_id': resource_id,
                    'name': name,
                    'type': rtype,
                    'reason': '; '.join(reason),
                    'metrics_summary': metrics
                })

        self._log('INFO', f'Found {len(idle)} idle/near-idle resources')
        return idle

    def identify_overprovisioned(self, metrics_data: Dict) -> List[Dict]:
        """Identify resources that are over-provisioned (using < 30% capacity)."""
        overprovisioned = []

        for resource_id, data in metrics_data.items():
            metrics = data.get('metrics', {})
            name = data.get('name', '')
            rtype = data.get('type', '')

            reasons = []

            # App Service Plans
            if rtype == 'Microsoft.Web/serverFarms':
                cpu = metrics.get('CpuPercentage', {})
                mem = metrics.get('MemoryPercentage', {})
                if 5 <= cpu.get('avg', 100) < 30 and cpu.get('max', 100) < 60:
                    reasons.append(
                        f"CPU: avg={cpu.get('avg')}%, max={cpu.get('max')}% "
                        f"(can downsize - max < 60%)"
                    )
                if 10 <= mem.get('avg', 100) < 30:
                    reasons.append(f"Memory: avg={mem.get('avg')}%")

            # VMs
            elif rtype == 'Microsoft.Compute/virtualMachines':
                cpu = metrics.get('Percentage CPU', {})
                if 5 <= cpu.get('avg', 100) < 30 and cpu.get('p95', 100) < 60:
                    reasons.append(
                        f"CPU: avg={cpu.get('avg')}%, p95={cpu.get('p95')}% "
                        f"(can downsize)"
                    )

            # SQL DBs
            elif 'Sql' in rtype:
                dtu = metrics.get('dtu_consumption_percent', {})
                if 5 <= dtu.get('avg', 100) < 30:
                    reasons.append(f"DTU: avg={dtu.get('avg')}% (can reduce tier)")

            # CosmosDB
            elif rtype == 'Microsoft.DocumentDB/databaseAccounts':
                ru = metrics.get('NormalizedRUConsumption', {})
                if ru.get('avg', 100) < 30:
                    reasons.append(f"RU consumption: avg={ru.get('avg')}% (reduce RUs)")

            if reasons:
                overprovisioned.append({
                    'resource_id': resource_id,
                    'name': name,
                    'type': rtype,
                    'reasons': reasons,
                    'recommendation': 'DOWNSIZE',
                    'estimated_savings_pct': '30-50%'
                })

        self._log('INFO', f'Found {len(overprovisioned)} over-provisioned resources')
        return overprovisioned
