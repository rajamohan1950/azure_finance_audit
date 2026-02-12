"""
Azure FinOps Audit - Report Generator
======================================
Generates comprehensive audit reports in multiple formats.
All reports are encrypted before writing to disk.
"""

import json
from datetime import datetime
from typing import Dict, List


class ReportGenerator:
    """Generate comprehensive FinOps audit reports."""

    def __init__(self, logger=None):
        self.logger = logger

    def generate_full_report(self, discovery_data: Dict, cost_data: Dict,
                              metrics_data: Dict, optimization_data: Dict,
                              forecast_data: Dict, templates_data: Dict) -> Dict:
        """Generate the master audit report."""

        report = {
            'report_metadata': {
                'title': 'Azure FinOps Audit Report',
                'generated_at': datetime.utcnow().isoformat(),
                'generated_by': 'Azure FinOps Audit System v1.0',
                'classification': 'CONFIDENTIAL - ENCRYPTED',
            },

            # ── Section 1: Executive Summary ────────────────────────────
            'executive_summary': self._generate_executive_summary(
                discovery_data, cost_data, optimization_data, forecast_data
            ),

            # ── Section 2: Current State ────────────────────────────────
            'current_state': {
                'infrastructure_inventory': self._summarize_inventory(discovery_data),
                'cost_breakdown': self._summarize_costs(cost_data),
                'network_topology': self._summarize_network(discovery_data),
                'resource_utilization': self._summarize_utilization(metrics_data),
            },

            # ── Section 3: Findings ─────────────────────────────────────
            'findings': {
                'total_recommendations': optimization_data.get('total_recommendations', 0),
                'total_monthly_savings': optimization_data.get('total_estimated_monthly_savings_inr', 0),
                'total_annual_savings': optimization_data.get('total_estimated_annual_savings_inr', 0),
                'by_category': optimization_data.get('savings_by_category', {}),
                'by_priority': self._group_by_priority(optimization_data.get('recommendations', [])),
                'by_effort': self._group_by_effort(optimization_data.get('recommendations', [])),
                'all_recommendations': optimization_data.get('recommendations', []),
            },

            # ── Section 4: Cost Forecast ────────────────────────────────
            'forecast': forecast_data,

            # ── Section 5: Implementation Plan ──────────────────────────
            'implementation_plan': {
                'arm_templates': templates_data,
                'phases': forecast_data.get('implementation_phases', []),
                'timeline': self._generate_timeline(optimization_data),
            },

            # ── Section 6: Raw Data (for deep analysis) ─────────────────
            'raw_data': {
                'discovery': discovery_data,
                'costs': cost_data,
                'metrics': metrics_data,
            },
        }

        return report

    def _generate_executive_summary(self, discovery: Dict, costs: Dict,
                                     optimization: Dict, forecast: Dict) -> Dict:
        """Generate executive summary."""
        total_savings = optimization.get('total_estimated_monthly_savings_inr', 0)
        recs = optimization.get('recommendations', [])

        # Count resources
        total_resources = 0
        for sub_data in discovery.get('subscriptions', {}).values():
            total_resources += len(sub_data.get('all_resources', []))

        p1_recs = [r for r in recs if r.get('priority') == 1]
        quick_wins = [r for r in recs if r.get('effort') == 'LOW']

        return {
            'total_azure_resources': total_resources,
            'subscriptions_audited': len(discovery.get('subscriptions', {})),
            'total_recommendations': len(recs),
            'critical_recommendations': len(p1_recs),
            'quick_wins': len(quick_wins),
            'estimated_monthly_savings_inr': total_savings,
            'estimated_annual_savings_inr': total_savings * 12,
            'savings_achievable_in_2_weeks': sum(
                r.get('estimated_monthly_savings_inr', 0) for r in quick_wins
            ),
            'top_5_actions': [{
                'id': r['id'],
                'action': r['action'],
                'resource': r['resource_name'],
                'savings': r['estimated_monthly_savings_inr'],
                'effort': r['effort'],
            } for r in recs[:5]],
        }

    def _summarize_inventory(self, discovery: Dict) -> Dict:
        """Summarize infrastructure inventory."""
        summary = {'by_type': {}, 'by_subscription': {}}

        for sub_id, sub_data in discovery.get('subscriptions', {}).items():
            sub_name = sub_data.get('info', {}).get('name', sub_id[:8])
            resources = sub_data.get('all_resources', [])

            type_counts = {}
            for r in resources:
                rtype = r.get('type', 'Unknown')
                type_counts[rtype] = type_counts.get(rtype, 0) + 1

            summary['by_subscription'][sub_name] = {
                'total_resources': len(resources),
                'resource_groups': len(sub_data.get('resource_groups', [])),
                'top_resource_types': dict(
                    sorted(type_counts.items(), key=lambda x: -x[1])[:15]
                ),
            }

            for rtype, count in type_counts.items():
                summary['by_type'][rtype] = summary['by_type'].get(rtype, 0) + count

        return summary

    def _summarize_costs(self, cost_data: Dict) -> Dict:
        """Summarize cost data."""
        return {
            'service_breakdown': cost_data.get('cost_by_service', {}),
            'resource_group_breakdown': cost_data.get('cost_by_resource_group', {}),
            'daily_trend': 'Available in raw_data.costs.daily_costs',
            'budgets': cost_data.get('budgets', []),
        }

    def _summarize_network(self, discovery: Dict) -> Dict:
        """Summarize network topology."""
        summary = {}
        for sub_id, sub_data in discovery.get('subscriptions', {}).items():
            net = sub_data.get('networking', {})
            summary[sub_id[:8]] = {
                'vnets': len(net.get('vnets', [])),
                'nsgs': len(net.get('nsgs', [])),
                'public_ips': len(net.get('public_ips', [])),
                'load_balancers': len(net.get('load_balancers', [])),
                'app_gateways': len(net.get('app_gateways', [])),
                'firewalls': len(net.get('firewalls', [])),
                'private_endpoints': len(net.get('private_endpoints', [])),
                'bastion_hosts': len(net.get('bastion_hosts', [])),
            }
        return summary

    def _summarize_utilization(self, metrics_data: Dict) -> Dict:
        """Summarize resource utilization."""
        if not metrics_data:
            return {'note': 'No metrics collected'}

        total = len(metrics_data)
        underutilized = 0

        for rid, data in metrics_data.items():
            metrics = data.get('metrics', {})
            for metric_name, values in metrics.items():
                if 'cpu' in metric_name.lower() or 'percent' in metric_name.lower():
                    if values.get('avg', 100) < 30:
                        underutilized += 1
                        break

        return {
            'resources_monitored': total,
            'underutilized_resources': underutilized,
            'underutilization_rate': f"{round(underutilized / max(total, 1) * 100, 1)}%",
        }

    def _group_by_priority(self, recs: List[Dict]) -> Dict:
        """Group recommendations by priority."""
        groups = {}
        for r in recs:
            p = r.get('priority', 99)
            key = f'P{p}'
            if key not in groups:
                groups[key] = {'count': 0, 'total_savings': 0, 'items': []}
            groups[key]['count'] += 1
            groups[key]['total_savings'] += r.get('estimated_monthly_savings_inr', 0)
            groups[key]['items'].append(r['id'])
        return groups

    def _group_by_effort(self, recs: List[Dict]) -> Dict:
        """Group recommendations by effort level."""
        groups = {}
        for r in recs:
            effort = r.get('effort', 'UNKNOWN')
            if effort not in groups:
                groups[effort] = {'count': 0, 'total_savings': 0}
            groups[effort]['count'] += 1
            groups[effort]['total_savings'] += r.get('estimated_monthly_savings_inr', 0)
        return groups

    def _generate_timeline(self, optimization_data: Dict) -> List[Dict]:
        """Generate implementation timeline."""
        recs = optimization_data.get('recommendations', [])

        return [
            {
                'week': '1-2',
                'phase': 'Quick Wins',
                'actions': [r['id'] for r in recs if r.get('effort') == 'LOW'][:10],
                'expected_savings': sum(
                    r.get('estimated_monthly_savings_inr', 0)
                    for r in recs if r.get('effort') == 'LOW'
                ),
            },
            {
                'week': '3-4',
                'phase': 'Medium Effort',
                'actions': [r['id'] for r in recs if r.get('effort') == 'MEDIUM'][:10],
                'expected_savings': sum(
                    r.get('estimated_monthly_savings_inr', 0)
                    for r in recs if r.get('effort') == 'MEDIUM'
                ),
            },
            {
                'week': '5-8',
                'phase': 'Architecture Changes',
                'actions': [r['id'] for r in recs if r.get('effort') == 'HIGH'][:10],
                'expected_savings': sum(
                    r.get('estimated_monthly_savings_inr', 0)
                    for r in recs if r.get('effort') == 'HIGH'
                ),
            },
        ]
